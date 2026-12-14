use chess::{Board, BoardStatus, ChessMove, Color, MoveGen, Piece};
use std::io::{self, BufRead, Write};
use std::str::FromStr;

const MATE: i32 = 100_000;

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

fn negamax(board: &Board, depth: u8, mut alpha: i32, beta: i32, ply: i32, nodes: &mut u64) -> i32 {
    *nodes += 1;
    match board.status() {
        BoardStatus::Checkmate => return -MATE + ply,
        BoardStatus::Stalemate => return 0,
        BoardStatus::Ongoing => {}
    }
    if depth == 0 { return if board.side_to_move() == Color::White { material(board) } else { -material(board) }; }

    let mut best = -MATE;
    for mv in MoveGen::new_legal(board) {
        let score = -negamax(&board.make_move_new(mv), depth - 1, -beta, -alpha, ply + 1, nodes);
        if score > best { best = score; }
        if score > alpha { alpha = score; }
        if alpha >= beta { break; }
    }
    best
}

fn parse_uci_move(board: &Board, text: &str) -> Option<ChessMove> {
    MoveGen::new_legal(board).find(|mv| mv.to_string() == text)
}

fn search(board: &Board, depth: u8) -> (Option<ChessMove>, i32, u64) {
    let mut best_move = None;
    let mut best = -MATE;
    let mut alpha = -MATE;
    let mut nodes = 0;
    for mv in MoveGen::new_legal(board) {
        let child = board.make_move_new(mv);
        let score = -negamax(&child, depth.saturating_sub(1), -MATE, -alpha, 1, &mut nodes);
        if score > best { best = score; best_move = Some(mv); }
        if score > alpha { alpha = score; }
    }
    (best_move, best, nodes)
}

fn handle_position(parts: &[&str]) -> Option<Board> {
    let mut board;
    let mut index;
    if parts.get(1) == Some(&"startpos") {
        board = Board::default(); index = 2;
    } else if parts.get(1) == Some(&"fen") {
        let end = parts.iter().position(|s| *s == "moves").unwrap_or(parts.len());
        let fen = parts.get(2..end)?.join(" ");
        board = Board::from_str(&fen).ok()?; index = end;
    } else { return None; }
    if parts.get(index) == Some(&"moves") {
        index += 1;
        while let Some(text) = parts.get(index) {
            let mv = parse_uci_move(&board, text)?;
            board = board.make_move_new(mv);
            index += 1;
        }
    }
    Some(board)
}

fn main() {
    let stdin = io::stdin();
    let mut stdout = io::BufWriter::new(io::stdout());
    let mut board = Board::default();
    let mut depth = 3u8;
    for line in stdin.lock().lines().flatten() {
        let parts: Vec<&str> = line.split_whitespace().collect();
        match parts.first().copied().unwrap_or("") {
            "uci" => { writeln!(stdout, "id name ChessSelfPlay Material Minimax").ok(); writeln!(stdout, "id author OpenBot prototype").ok(); writeln!(stdout, "uciok").ok(); }
            "isready" => { writeln!(stdout, "readyok").ok(); }
            "ucinewgame" => board = Board::default(),
            "position" => if let Some(b) = handle_position(&parts) { board = b; },
            "go" => {
                if let Some(i) = parts.iter().position(|s| *s == "depth") { depth = parts.get(i + 1).and_then(|s| s.parse().ok()).unwrap_or(depth).clamp(1, 8); }
                let (mv, score, nodes) = search(&board, depth);
                let cp = if board.side_to_move() == Color::White { score } else { -score };
                writeln!(stdout, "info depth {} score cp {} nodes {}", depth, cp, nodes).ok();
                writeln!(stdout, "bestmove {}", mv.map(|m| m.to_string()).unwrap_or_else(|| "0000".into())).ok();
            }
            "quit" => break,
            _ => {}
        }
        stdout.flush().ok();
    }
}
