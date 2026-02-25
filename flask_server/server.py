import json
import uuid
from flask import Flask, request, jsonify
from flask_cors import CORS

from shared.config import SERVER_HOST, SERVER_PORT, DEBUG
from shared.models import GameStatus
from .database import Database

app = Flask(__name__)
CORS(app)


def check_winner(board):
    for i in range(3):
        if board[i][0] == board[i][1] == board[i][2] and board[i][0] is not None:
            return board[i][0]
        if board[0][i] == board[1][i] == board[2][i] and board[0][i] is not None:
            return board[0][i]

    if board[0][0] == board[1][1] == board[2][2] and board[0][0] is not None:
        return board[0][0]
    if board[0][2] == board[1][1] == board[2][0] and board[0][2] is not None:
        return board[0][2]

    return None


@app.route('/')
def index():
    return 'Tic-Tac-Toe Server is running!'


@app.route('/get_user', methods=['GET'])
def get_user():
    user_id = request.args.get('user_id', None, str)
    tg_id = request.args.get('tg_id', None, int)
    if user_id is None and tg_id is None:
        return jsonify({"status": 400, "body": {"error": "user_id or tg_id is required"}})

    db = Database()
    user = db.get_user(user_id, tg_id)
    db.close()

    if user is None:
        return jsonify({"status": 404, "body": {"error": "user not found"}})

    return jsonify({"status": 200, "body": {"user": user.__dict__}})


@app.route('/create_user', methods=['GET'])
def create_user():
    tg_id = request.args.get('tg_id', None, int)
    username = request.args.get('username', None, str)

    if tg_id is None:
        return jsonify({"status": 400, "body": {"error": "tg_id is required"}})
    if username is None:
        return jsonify({"status": 400, "body": {"error": "username is required"}})

    user_id = str(uuid.uuid4())

    db = Database()
    user = db.create_user(user_id, tg_id, username)
    db.close()

    if user is None:
        return jsonify({"status": 500, "body": {"error": "error while adding user"}})

    return jsonify({"status": 200, "body": {"user": user.__dict__}})


@app.route('/join_game', methods=['GET'])
def join_game():
    user_id = request.args.get('user_id', None, str)
    if user_id is None:
        return jsonify({"status": 400, "body": {"error": "user_id is required"}})

    db = Database()

    already_joined_game = db.get_game_by_user_id_and_status(user_id, GameStatus.ACTIVE)
    if already_joined_game is not None:
        game_users = db.get_game_users(already_joined_game.game_id)
        db.close()
        return jsonify({"status": 200, "body": {
            "game": already_joined_game.__dict__,
            "users": [x.__dict__ for x in game_users],
        }})

    game = db.get_game_by_status(GameStatus.NEW)
    if game is not None:
        game_users = db.get_game_users(game.game_id)
        sign = '0' if len(game_users) == 1 else 'X'

        game_user = db.add_user_to_game(game.game_id, user_id, sign)
        if game_user is None:
            db.close()
            return jsonify({"status": 500, "body": {"error": "error while adding user to game"}})

        game_users.append(game_user)
        if len(game_users) == 2:
            game = db.update_game_status(game.game_id, GameStatus.ACTIVE)
            if game is None:
                db.close()
                return jsonify({"status": 500, "body": {"error": "error while starting game"}})
        db.close()
        return jsonify({"status": 200, "body": {
            "game": game.__dict__,
            "users": [x.__dict__ for x in game_users],
        }})

    game = db.create_game()
    if game is None:
        db.close()
        return jsonify({"status": 500, "body": {"error": "error while creating game"}})

    game_user = db.add_user_to_game(game.game_id, user_id, 'X')
    if game_user is None:
        db.close()
        return jsonify({"status": 500, "body": {"error": "error while adding user to game"}})

    db.close()
    return jsonify({"status": 200, "body": {
        "game": game.__dict__,
        "users": [game_user.__dict__],
    }})


@app.route('/leave_game', methods=['GET'])
def leave_game():
    user_id = request.args.get('user_id', None, str)
    game_id = request.args.get('game_id', None, int)
    if user_id is None:
        return jsonify({"status": 400, "body": {"error": "user_id is required"}})
    if game_id is None:
        return jsonify({"status": 400, "body": {"error": "game_id is required"}})

    db = Database()

    game = db.get_game_by_id(game_id)
    if game is None:
        db.close()
        return jsonify({"status": 404, "body": {"error": "game not found"}})

    game_users = db.get_game_users(game_id)
    if len(game_users) == 1:
        db.update_game_status(game_id, GameStatus.NEW)
    elif len(game_users) == 2:
        db.update_game_status(game_id, GameStatus.FINISHED)
        winner = [x for x in game_users if x.user_id != user_id][0]
        db.create_win(game_id, winner.user_id)
        db.update_game_winner(game_id, winner.user_id)

    db.remove_user_from_game(game_id, user_id)
    db.close()
    return jsonify({"status": 200, "body": {"removed": "ok"}})


@app.route('/get_active_game_by_user_id', methods=['GET'])
def get_game():
    user_id = request.args.get('user_id', None, str)
    if user_id is None:
        return jsonify({"status": 400, "body": {"error": "user_id is required"}})

    db = Database()
    game = db.get_game_by_user_id_and_status(user_id, GameStatus.ACTIVE)

    if game is None:
        return jsonify({"status": 404, "body": {"error": "game not found"}})

    game_users = db.get_game_users(game.game_id)
    moves = db.get_moves(game.game_id)
    db.close()

    return jsonify({"status": 200, "body": {
        "game": game.__dict__,
        "users": [x.__dict__ for x in game_users],
        "moves": [x.__dict__ for x in moves],
    }})


@app.route('/get_game_info', methods=['GET'])
def get_game_info():
    game_id = request.args.get('game_id', None, type=int)
    if game_id is None:
        return jsonify({"status": 400, "body": {"error": "game_id is required"}})

    db = Database()
    game_users = db.get_game_users(game_id)
    game = db.get_game_by_id(game_id)
    moves = db.get_moves(game_id)
    db.close()

    if game is None:
        return jsonify({"status": 404, "body": {"error": "game not found"}})

    return jsonify({"status": 200, "body": {
        "game": game.__dict__,
        "users": [x.__dict__ for x in game_users],
        "moves": [x.__dict__ for x in moves],
    }})


@app.route('/make_move', methods=['GET'])
def make_move():
    game_id = request.args.get('game_id', None, type=int)
    user_id = request.args.get('user_id', None, str)
    row = request.args.get('row', None, type=int)
    col = request.args.get('col', None, type=int)
    sign = request.args.get('sign', None, str)

    if game_id is None:
        return jsonify({"status": 400, "body": {"error": "game_id is required"}})
    if user_id is None:
        return jsonify({"status": 400, "body": {"error": "user_id is required"}})
    if row is None:
        return jsonify({"status": 400, "body": {"error": "row is required"}})
    if col is None:
        return jsonify({"status": 400, "body": {"error": "col is required"}})
    if sign is None:
        return jsonify({"status": 400, "body": {"error": "sign is required"}})

    db = Database()
    game = db.get_game_by_id(game_id)
    if game is None:
        db.close()
        return jsonify({"status": 404, "body": {"error": "game not found"}})

    moves = db.get_moves(game_id)
    count_x = len([x for x in moves if x.sign == 'X'])
    count_0 = len([x for x in moves if x.sign == '0'])

    if sign == 'X' and count_x > count_0:
        db.close()
        return jsonify({"status": 400, "body": {"error": "not your turn"}})
    if sign == '0' and count_0 >= count_x:
        db.close()
        return jsonify({"status": 400, "body": {"error": "not your turn"}})

    move = db.create_move(game_id, user_id, col, row, sign)
    if move is None:
        db.close()
        return jsonify({"status": 500, "body": {"error": "error while making move"}})

    moves = db.get_moves(game_id)
    board = [[None for _ in range(3)] for _ in range(3)]
    for move in moves:
        board[move.row][move.col] = move.sign

    winner_sign = check_winner(board)
    if winner_sign is not None:
        game = db.update_game_status(game_id, GameStatus.FINISHED)
        if game is None:
            db.close()
            return jsonify({"status": 500, "body": {"error": "error while finishing game"}})
        users = db.get_game_users(game_id)
        winner = [x for x in users if x.sign == winner_sign][0]
        db.create_win(game_id, winner.user_id)
        db.update_game_winner(game_id, winner.user_id)

    if len(moves) == 9:
        game = db.update_game_status(game_id, GameStatus.FINISHED)
        if game is None:
            db.close()
            return jsonify({"status": 500, "body": {"error": "error while finishing game"}})

    db.close()
    return jsonify({"status": 200, "body": {"move": move.__dict__}})


@app.route('/get_rating', methods=['GET'])
def get_rating():
    db = Database()
    rating = db.get_rating()
    if rating is None:
        db.close()
        return jsonify({"status": 500, "body": {"error": "error while getting rating"}})
    db.close()
    return jsonify({"status": 200, "body": {"rating": [x.__dict__ for x in rating]}})


def run_server():
    app.run(host=SERVER_HOST, port=SERVER_PORT, debug=DEBUG, use_reloader=False)