//! Minimal UCI reference engine: fixed material values, alpha-beta, and capture quiescence.
//! Supports `uci`, `isready`, `ucinewgame`, `position`, `go depth/nodes/movetime/time`, `stop`, and `quit`.
//! It has no positional terms, transposition table, or draw-claim command; claimable draws are
//! treated as draw options during search, while automatic 75-move/fivefold/dead-position draws
//! are terminal. It is intentionally a small reference, not a tournament player.

use chess::{Board, BoardStatus, ChessMove, Color, MoveGen, Piece};
use std::io::{self, BufRead, BufWriter, Write};
use std::str::FromStr;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc, Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

const MATE: i32 = 100_000;
const MAX_DEPTH: u8 = 64;

fn material(board: &Board) -> i32 {
    let values = [100, 320, 330, 500, 900, 0];
    let mut score = 0;
    for (piece, value) in [Piece::Pawn, Piece::Knight, Piece::Bishop, Piece::Rook, Piece::Queen, Piece::King]
        .iter().zip(values.iter())
    {
        let white = (board.pieces(*piece) & board.color_combined(Color::White)).popcnt() as i32;
        let black = (board.pieces(*piece) & board.color_combined(Color::Black)).popcnt() as i32;
        score += (white - black) * value;
    }
    score
}

#[derive(Clone)]
struct Position {
    board: Board,
    hashes: Vec<u64>,
    halfmove_clock: u16,
}

fn insufficient_material(board: &Board) -> bool {
    if board.pieces(Piece::Pawn).popcnt() > 0
        || board.pieces(Piece::Rook).popcnt() > 0
        || board.pieces(Piece::Queen).popcnt() > 0
    {
        return false;
    }
    let knights = board.pieces(Piece::Knight).popcnt();
    let bishops = board.pieces(Piece::Bishop).popcnt();
    if knights + bishops <= 1 {
        return true;
    }
    if knights == 0 {
        let mut square_color = None;
        for square in *board.pieces(Piece::Bishop) {
            let color = (square.get_file().to_index() + square.get_rank().to_index()) % 2;
            if square_color.is_some_and(|known| known != color) {
                return false;
            }
            square_color = Some(color);
        }
        return true;
    }
    false
}

fn is_claimable_draw(board: &Board, position: &Position) -> bool {
    position.halfmove_clock >= 100
        || position.hashes.iter().filter(|hash| **hash == board.get_hash()).count() >= 3
}

fn is_automatic_draw(board: &Board, position: &Position) -> bool {
    position.halfmove_clock >= 150
        || position.hashes.iter().filter(|hash| **hash == board.get_hash()).count() >= 5
        || insufficient_material(board)
}

fn is_en_passant(board: &Board, mv: ChessMove) -> bool {
    board.piece_on(mv.get_source()) == Some(Piece::Pawn)
        && board.en_passant().map(|square| square.uforward(board.side_to_move())) == Some(mv.get_dest())
        && board.piece_on(mv.get_dest()).is_none()
}

fn is_capture(board: &Board, mv: ChessMove) -> bool {
    board.piece_on(mv.get_dest()).is_some()
        || is_en_passant(board, mv)
}

fn move_resets_draw_counters(board: &Board, mv: ChessMove) -> bool {
    board.piece_on(mv.get_source()) == Some(Piece::Pawn)
        || board.piece_on(mv.get_dest()).is_some()
        || is_en_passant(board, mv)
}

fn parse_uci_move(board: &Board, text: &str) -> Option<ChessMove> {
    MoveGen::new_legal(board).find(|mv| mv.to_string() == text)
}

fn parse_position(parts: &[&str]) -> Option<Position> {
    let (mut board, mut halfmove_clock, mut index) = if parts.get(1) == Some(&"startpos") {
        if parts.get(2).is_some_and(|part| *part != "moves") {
            return None;
        }
        (Board::default(), 0, 2)
    } else if parts.get(1) == Some(&"fen") {
        let end = parts.iter().position(|part| *part == "moves").unwrap_or(parts.len());
        let fen = parts.get(2..end)?.join(" ");
        let fields: Vec<&str> = fen.split_whitespace().collect();
        if fields.len() != 4 && fields.len() != 6 {
            return None;
        }
        let halfmove = fields.get(4).unwrap_or(&"0").parse::<u16>().ok()?;
        if let Some(fullmove) = fields.get(5) {
            if fullmove.parse::<u32>().ok()? == 0 {
                return None;
            }
        }
        if fields[0].matches('K').count() != 1 || fields[0].matches('k').count() != 1 {
            return None;
        }
        let parsed = Board::from_str(&fen).ok()?;
        if (parsed.pieces(Piece::King) & parsed.color_combined(Color::White)).popcnt() != 1
            || (parsed.pieces(Piece::King) & parsed.color_combined(Color::Black)).popcnt() != 1
        {
            return None;
        }
        (parsed, halfmove, end)
    } else {
        return None;
    };

    let mut hashes = vec![board.get_hash()];
    if parts.get(index) == Some(&"moves") {
        index += 1;
        while let Some(text) = parts.get(index) {
            let mv = parse_uci_move(&board, text)?;
            if move_resets_draw_counters(&board, mv) {
                halfmove_clock = 0;
            } else {
                halfmove_clock = halfmove_clock.saturating_add(1);
            }
            board = board.make_move_new(mv);
            hashes.push(board.get_hash());
            index += 1;
        }
    }
    Some(Position { board, hashes, halfmove_clock })
}

struct SearchLimits {
    max_depth: u8,
    max_nodes: Option<u64>,
    deadline: Option<Instant>,
}

struct SearchContext<'a> {
    nodes: u64,
    limits: SearchLimits,
    stop: &'a AtomicBool,
}

impl SearchContext<'_> {
    fn cancelled(&self) -> bool {
        self.stop.load(Ordering::Relaxed)
            || self.limits.deadline.is_some_and(|deadline| Instant::now() >= deadline)
    }

    fn interrupted(&self) -> bool {
        if self.cancelled() {
            return true;
        }
        if self.limits.max_nodes.is_some_and(|limit| self.nodes >= limit) {
            self.stop.store(true, Ordering::Relaxed);
            return true;
        }
        false
    }
}

fn quiescence(
    board: &Board,
    position: &mut Position,
    mut alpha: i32,
    beta: i32,
    ply: i32,
    context: &mut SearchContext,
    already_counted: bool,
) -> Option<i32> {
    if already_counted {
        if context.cancelled() {
            return None;
        }
    } else {
        if context.interrupted() {
            return None;
        }
        context.nodes += 1;
    }
    match board.status() {
        BoardStatus::Checkmate => return Some(-MATE + ply),
        BoardStatus::Stalemate => return Some(0),
        BoardStatus::Ongoing => {}
    }
    if is_automatic_draw(board, position) {
        return Some(0);
    }

    let in_check = board.checkers().popcnt() > 0;
    let stand_pat = {
        let score = material(board);
        if board.side_to_move() == Color::White { score } else { -score }
    };
    let mut best = if is_claimable_draw(board, position) { 0 } else { -MATE };
    if !in_check {
        best = best.max(stand_pat);
        if best >= beta {
            return Some(best);
        }
        alpha = alpha.max(best);
    }

    let mut moves: Vec<ChessMove> = MoveGen::new_legal(board)
        .filter(|mv| in_check || is_capture(board, *mv) || mv.get_promotion().is_some())
        .collect();
    moves.sort_by_key(|mv| (!is_capture(board, *mv), mv.to_string()));
    for mv in moves {
        let resets = move_resets_draw_counters(board, mv);
        let child = board.make_move_new(mv);
        let child_hash = child.get_hash();
        let repetition_claim = position.hashes.iter().filter(|hash| **hash == child_hash).count() >= 2;
        let fifty_move_claim = position.halfmove_clock >= 99 && !resets;
        let can_claim_after_move = (repetition_claim || fifty_move_claim)
            && child.status() != BoardStatus::Checkmate;
        let score = if can_claim_after_move {
            0
        } else {
            let previous_halfmove = position.halfmove_clock;
            position.halfmove_clock = if resets { 0 } else { previous_halfmove.saturating_add(1) };
            position.hashes.push(child_hash);
            let searched = quiescence(&child, position, -beta, -alpha, ply + 1, context, false);
            position.hashes.pop();
            position.halfmove_clock = previous_halfmove;
            -searched?
        };
        best = best.max(score);
        alpha = alpha.max(score);
        if alpha >= beta {
            break;
        }
    }
    Some(best)
}

fn negamax(
    board: &Board,
    position: &mut Position,
    depth: u8,
    mut alpha: i32,
    beta: i32,
    ply: i32,
    context: &mut SearchContext,
) -> Option<i32> {
    if context.interrupted() {
        return None;
    }
    context.nodes += 1;
    match board.status() {
        BoardStatus::Checkmate => return Some(-MATE + ply),
        BoardStatus::Stalemate => return Some(0),
        BoardStatus::Ongoing => {}
    }
    if is_automatic_draw(board, position) {
        return Some(0);
    }
    if depth == 0 {
        return quiescence(board, position, alpha, beta, ply, context, true);
    }

    let mut moves: Vec<ChessMove> = MoveGen::new_legal(board).collect();
    moves.sort_by_key(|mv| mv.to_string());
    let mut best = if is_claimable_draw(board, position) { 0 } else { -MATE };
    if best > alpha {
        alpha = best;
    }
    for mv in moves {
        let resets = move_resets_draw_counters(board, mv);
        let child = board.make_move_new(mv);
        let child_hash = child.get_hash();
        let repetition_claim = position.hashes.iter().filter(|hash| **hash == child_hash).count() >= 2;
        let fifty_move_claim = position.halfmove_clock >= 99 && !resets;
        let can_claim_after_move = (repetition_claim || fifty_move_claim)
            && child.status() != BoardStatus::Checkmate;
        let score = if can_claim_after_move {
            0
        } else {
            let previous_halfmove = position.halfmove_clock;
            position.halfmove_clock = if resets { 0 } else { previous_halfmove.saturating_add(1) };
            position.hashes.push(child_hash);
            let searched = negamax(&child, position, depth - 1, -beta, -alpha, ply + 1, context);
            position.hashes.pop();
            position.halfmove_clock = previous_halfmove;
            -searched?
        };
        if score > best {
            best = score;
        }
        if score > alpha {
            alpha = score;
        }
        if alpha >= beta {
            break;
        }
        if context.interrupted() {
            return None;
        }
    }
    Some(best)
}

fn search_depth(board: &Board, position: &mut Position, depth: u8,
                context: &mut SearchContext) -> Option<(Option<ChessMove>, i32)> {
    match board.status() {
        BoardStatus::Checkmate => return Some((None, -MATE)),
        BoardStatus::Stalemate => return Some((None, 0)),
        BoardStatus::Ongoing => {}
    }
    if is_automatic_draw(board, position) {
        return Some((None, 0));
    }
    let mut moves: Vec<ChessMove> = MoveGen::new_legal(board).collect();
    moves.sort_by_key(|mv| mv.to_string());
    let mut best_move = moves.first().copied();
    let mut best = -MATE;
    let mut alpha = -MATE;
    for mv in moves {
        if context.interrupted() {
            return None;
        }
        let resets = move_resets_draw_counters(board, mv);
        let child = board.make_move_new(mv);
        let child_hash = child.get_hash();
        let repetition_claim = position.hashes.iter().filter(|hash| **hash == child_hash).count() >= 2;
        let fifty_move_claim = position.halfmove_clock >= 99 && !resets;
        let can_claim_after_move = (repetition_claim || fifty_move_claim)
            && child.status() != BoardStatus::Checkmate;
        let score = if can_claim_after_move {
            0
        } else {
            let previous_halfmove = position.halfmove_clock;
            position.halfmove_clock = if resets { 0 } else { previous_halfmove.saturating_add(1) };
            position.hashes.push(child_hash);
            let searched = negamax(&child, position, depth.saturating_sub(1), -MATE, -alpha, 1, context);
            position.hashes.pop();
            position.halfmove_clock = previous_halfmove;
            -searched?
        };
        if score > best {
            best = score;
            best_move = Some(mv);
        }
        if score > alpha {
            alpha = score;
        }
    }
    Some((best_move, best))
}

struct SearchResult {
    best_move: Option<ChessMove>,
    score: i32,
    completed_depth: u8,
    nodes: u64,
}

fn search(board: &Board, position: &mut Position, limits: SearchLimits,
           stop: &AtomicBool) -> SearchResult {
    let fallback = MoveGen::new_legal(board).min_by_key(|mv| mv.to_string());
    let mut result = SearchResult { best_move: fallback, score: 0, completed_depth: 0, nodes: 0 };
    let mut context = SearchContext { nodes: 0, limits, stop };
    for depth in 1..=context.limits.max_depth {
        match search_depth(board, position, depth, &mut context) {
            Some((best_move, score)) => {
                result.best_move = best_move;
                result.score = score;
                result.completed_depth = depth;
                result.nodes = context.nodes;
            }
            None => break,
        }
        if context.interrupted() {
            break;
        }
    }
    result.nodes = context.nodes;
    result
}

fn parse_go(parts: &[&str], side_to_move: Color) -> SearchLimits {
    let value = |key: &str| -> Option<u64> {
        parts.iter().position(|part| *part == key)
            .and_then(|index| parts.get(index + 1))
            .and_then(|text| text.parse::<u64>().ok())
    };
    let infinite = parts.contains(&"infinite");
    let depth = value("depth").map(|n| n.clamp(1, MAX_DEPTH as u64) as u8)
        .unwrap_or(if infinite { MAX_DEPTH } else { 4 });
    let max_nodes = value("nodes").filter(|n| *n > 0);
    let movetime = value("movetime");
    let (remaining, increment) = match side_to_move {
        Color::White => (value("wtime"), value("winc").unwrap_or(0)),
        Color::Black => (value("btime"), value("binc").unwrap_or(0)),
    };
    const TIME_OVERHEAD_MS: u64 = 30;
    let time_budget = movetime.map(|ms| ms.saturating_sub(TIME_OVERHEAD_MS))
        .or_else(|| remaining.map(|ms| {
            let usable = ms.saturating_sub(TIME_OVERHEAD_MS);
            let allocation = usable / 25 + increment.saturating_mul(3) / 4;
            allocation.min(usable)
        }));
    let deadline = time_budget.map(|ms| Instant::now() + Duration::from_millis(ms));
    SearchLimits { max_depth: depth, max_nodes, deadline }
}

fn write_line(output: &Arc<Mutex<BufWriter<io::Stdout>>>, line: &str) {
    if let Ok(mut writer) = output.lock() {
        let _ = writeln!(writer, "{line}");
        let _ = writer.flush();
    }
}

fn stop_search(active: &mut Option<(Arc<AtomicBool>, JoinHandle<()>)>) {
    if let Some((flag, handle)) = active.take() {
        flag.store(true, Ordering::Relaxed);
        let _ = handle.join();
    }
}

fn main() {
    let (sender, receiver) = mpsc::channel::<String>();
    thread::spawn(move || {
        for line in io::stdin().lock().lines() {
            match line {
            Ok(line) => {
                if sender.send(line).is_err() {
                    break;
                }
            }
            Err(_) => break,
            }
        }
    });

    let output = Arc::new(Mutex::new(BufWriter::new(io::stdout())));
    let initial_board = Board::default();
    let initial_hash = initial_board.get_hash();
    let mut position = Position { board: initial_board, hashes: vec![initial_hash], halfmove_clock: 0 };
    let mut position_valid = true;
    let mut active: Option<(Arc<AtomicBool>, JoinHandle<()>)> = None;
    while let Ok(line) = receiver.recv() {
        let parts: Vec<&str> = line.split_whitespace().collect();
        match parts.first().copied().unwrap_or("") {
            "uci" => {
                write_line(&output, "id name ChessLab Material Reference");
                write_line(&output, "id author ChessLab contributors");
                write_line(&output, "uciok");
            }
            "isready" => write_line(&output, "readyok"),
            "ucinewgame" => {
                stop_search(&mut active);
                let board = Board::default();
                let hash = board.get_hash();
                position = Position { board, hashes: vec![hash], halfmove_clock: 0 };
                position_valid = true;
            }
            "position" => {
                stop_search(&mut active);
                match parse_position(&parts) {
                    Some(parsed) => {
                        position = parsed;
                        position_valid = true;
                    }
                    None => {
                        position_valid = false;
                        write_line(&output, "info string invalid position command");
                    }
                }
            }
            "go" => {
                stop_search(&mut active);
                if !position_valid {
                    write_line(&output, "info string cannot search an invalid position");
                    write_line(&output, "bestmove 0000");
                    continue;
                }
                let stop = Arc::new(AtomicBool::new(false));
                let worker_stop = Arc::clone(&stop);
                let worker_output = Arc::clone(&output);
                let mut worker_position = position.clone();
                let limits = parse_go(&parts, position.board.side_to_move());
                let handle = thread::spawn(move || {
                    let draw_claim_available = is_claimable_draw(&worker_position.board, &worker_position);
                    let result = search(&worker_position.board, &mut worker_position, limits, &worker_stop);
                    let score = if result.score.abs() > MATE - 1_000 {
                        let plies = MATE - result.score.abs();
                        let moves = if result.score > 0 { (plies + 1) / 2 } else { plies / 2 };
                        format!("score mate {}", if result.score > 0 { moves } else { -moves })
                    } else {
                        format!("score cp {}", result.score)
                    };
                    if draw_claim_available {
                        write_line(
                            &worker_output,
                            "info string draw claim available; host must handle the claim",
                        );
                    }
                    write_line(&worker_output, &format!(
                        "info depth {} {} nodes {}", result.completed_depth, score, result.nodes));
                    write_line(&worker_output, &format!(
                        "bestmove {}", result.best_move.map(|mv| mv.to_string()).unwrap_or_else(|| "0000".into())));
                });
                active = Some((stop, handle));
            }
            "stop" => stop_search(&mut active),
            "quit" => {
                stop_search(&mut active);
                break;
            }
            "" | "debug" | "setoption" | "register" | "ponderhit" => {}
            _ => {}
        }
    }
    stop_search(&mut active);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detects_insufficient_material_and_bishop_color_draws() {
        let bare_kings = Board::from_str("7k/8/8/8/8/8/8/K7 w - - 0 1").unwrap();
        let king_and_bishop = Board::from_str("7k/8/8/8/8/8/8/KB6 w - - 0 1").unwrap();
        let opposite_color_bishops = Board::from_str("7k/8/8/8/8/8/7b/KB6 w - - 0 1").unwrap();
        assert!(insufficient_material(&bare_kings));
        assert!(insufficient_material(&king_and_bishop));
        assert!(!insufficient_material(&opposite_color_bishops));
    }

    #[test]
    fn position_parser_tracks_threefold_history_and_halfmoves() {
        let parts: Vec<&str> = "position startpos moves g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1 f6g8"
            .split_whitespace().collect();
        let position = parse_position(&parts).unwrap();
        assert_eq!(position.hashes.len(), 9);
        assert!(is_claimable_draw(&position.board, &position));
        assert_eq!(position.halfmove_clock, 8);
    }

    #[test]
    fn accepts_four_field_fen_and_defaults_halfmove_clock() {
        let position = parse_position(&["position", "fen", "7k/8/8/8/8/8/8/K7", "w", "-", "-"])
            .unwrap();
        assert_eq!(position.halfmove_clock, 0);
    }

    #[test]
    fn rejects_fen_without_both_kings() {
        assert!(parse_position(&["position", "fen", "8/8/8/8/8/8/8/8", "w", "-", "-"])
            .is_none());
    }

    #[test]
    fn en_passant_is_a_capture_and_resets_the_draw_clock() {
        let position = parse_position(&[
            "position", "fen", "7k/8/8/3pP3/8/8/8/K7", "w", "-", "d6", "0", "1",
        ])
        .unwrap();
        let mv = parse_uci_move(&position.board, "e5d6").unwrap();
        assert!(is_en_passant(&position.board, mv));
        assert!(is_capture(&position.board, mv));
        assert!(move_resets_draw_counters(&position.board, mv));
    }

    #[test]
    fn time_budget_never_exceeds_available_time() {
        let now = Instant::now();
        let fast = parse_go(&["go", "wtime", "50", "winc", "2000"], Color::White);
        assert!(fast.deadline.unwrap() <= now + Duration::from_millis(50));
        let short_movetime = parse_go(&["go", "movetime", "10"], Color::White);
        assert!(short_movetime.deadline.unwrap() <= now + Duration::from_millis(10));
    }

    #[test]
    fn recognizes_automatic_seventy_five_move_draw() {
        let parts: Vec<&str> = "position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 150 76"
            .split_whitespace().collect();
        let position = parse_position(&parts).unwrap();
        assert!(is_automatic_draw(&position.board, &position));
    }

    #[test]
    fn uci_search_returns_a_legal_move() {
        let mut position = parse_position(&["position", "startpos"]).unwrap();
        let stop = AtomicBool::new(false);
        let board = position.board.clone();
        let result = search(
            &board,
            &mut position,
            SearchLimits { max_depth: 2, max_nodes: None, deadline: None },
            &stop,
        );
        assert!(result.best_move.is_some_and(|mv| board.legal(mv)));
        assert_eq!(result.completed_depth, 2);
    }
}
