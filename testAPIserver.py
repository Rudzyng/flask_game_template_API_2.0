"""
Минимальный тестовый сервер API портала (заглушка) — для проверки server.py.

Запуск:  python testAPIserver.py      (http://127.0.0.1:9001/api)
Порт/хост: переменные окружения PORT (9001) и HOST (0.0.0.0).

Эндпоинты портала:
  GET  /                                 — главная: две кнопки запуска игры (залогиненный / анонимный)
  GET  /launch?mode=logged|anonymous     — запустить server.py, создать сессию и открыть игру
  GET/POST /api/start?sessionId=<id>     — создать анонимную сессию
  GET  /api/sessions/<sessionId>         — {"userId", "name", "points"}; {} для анонимного/неизвестного
  POST /api/sessions/<sessionId>/points  — увеличить очки {"points", "missionId", "deltatime"} (deltatime — секунды)
  POST /api/account/login                — {"sessionId", "login", "password"} -> {"sessionId", "userId", "name", "points"} или {}
  GET  /api/results                      — история начислений (для проверки)

"""
import os
import socket
import subprocess
import sys
import time
import uuid
from urllib.parse import urlparse

from flask import Flask, jsonify, redirect, request

app = Flask(__name__)
app.json.ensure_ascii = False

# адрес игры (server.py), которую запускает кнопка на главной странице
GAME_URL = os.environ.get("GAME_URL", "http://127.0.0.1:5000").rstrip("/")

USERS = {
    "chert": {"password": "123", "UserId": 1, "Name": "Вася", "Points": 6},
    "test": {"password": "123", "UserId": 2, "Name": "Ломатель", "Points": 0},
}
# логин, под которым запускается игра кнопкой «для залогиненного пользователя»
DEFAULT_LOGIN = "chert"
# sessionId -> {"login": None | логин} — None означает анонимного пользователя
SESSIONS = {}
RESULTS = []


def create_session(session_id: str, login: str | None = None) -> dict:
    """Создать сессию (если её ещё нет). login=None — анонимный пользователь."""
    if session_id not in SESSIONS:
        SESSIONS[session_id] = {"login": login}
        if login:
            u = USERS[login]
            print(f"[START] sessionId={session_id} -> {login} (UserId={u['UserId']}, Name='{u['Name']}')", flush=True)
        else:
            print(f"[START] sessionId={session_id} -> анонимный пользователь", flush=True)
    return SESSIONS[session_id]


def player(session_id: str):
    """Данные игрока сессии: из USERS, если залогинен, иначе None (анонимный)."""
    s = SESSIONS.get(session_id)
    if not s or not s["login"]:
        return None
    return USERS[s["login"]]


def public(u: dict) -> dict:
    # формат полей как у реального API портала (camelCase) — под server.py
    return {"userId": u["UserId"], "name": u["Name"], "points": u["Points"]}


@app.get("/")
def index():
    """Главная страница тестового портала: две кнопки запуска игры."""
    return """
    <!doctype html>
    <html lang="ru">
    <head><meta charset="utf-8"><title>Тестовый портал</title></head>
    <body style="font-family: sans-serif; padding: 40px;">
        <form action="/launch" method="get" style="display: flex; gap: 16px; flex-wrap: wrap;">
            <button type="submit" name="mode" value="logged"
                    style="font-size: 20px; padding: 10px 24px; cursor: pointer;">Старт игры для залогиненного пользователя</button>
            <button type="submit" name="mode" value="anonymous"
                    style="font-size: 20px; padding: 10px 24px; cursor: pointer;">Старт игры для анонимного пользователя</button>
        </form>
    </body>
    </html>
    """


def game_is_running() -> bool:
    u = urlparse(GAME_URL)
    try:
        with socket.create_connection((u.hostname or "127.0.0.1", u.port or 80), timeout=0.5):
            return True
    except OSError:
        return False


def start_game() -> None:
    """Запустить server.py, если он ещё не запущен, и дождаться открытия порта."""
    if game_is_running():
        return
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py")
    print(f"[LAUNCH] запускаю игру: {script}", flush=True)
    subprocess.Popen([sys.executable, script], cwd=os.path.dirname(script))
    for _ in range(100):  # ждём до 10 секунд
        if game_is_running():
            return
        time.sleep(0.1)


@app.get("/launch")
def launch():
    """Запустить игру, создать сессию (залогиненную или анонимную) и открыть {GameUrl}/start?sessionId=..."""
    start_game()
    if not game_is_running():
        return "Не удалось запустить server.py", 500

    mode = request.args.get("mode", "logged")
    session_id = uuid.uuid4().hex[:8]
    if mode == "anonymous":
        create_session(session_id)
    else:
        create_session(session_id, login=DEFAULT_LOGIN)
    url = f"{GAME_URL}/start?sessionId={session_id}"
    print(f"[LAUNCH] mode={mode} sessionId={session_id} -> {url}", flush=True)
    return redirect(url)


@app.route("/api/start", methods=["GET", "POST"])
def start():
    data = request.get_json(silent=True) or {}
    session_id = request.args.get("sessionId") or data.get("sessionId") or request.form.get("sessionId")
    if not session_id:
        return jsonify({"error": "нужен sessionId"}), 400
    create_session(session_id)  # анонимная сессия
    u = player(session_id)
    return jsonify(public(u) if u else {})


@app.get("/api/sessions/<session_id>")
def get_session(session_id):
    u = player(session_id)
    if not u:
        return jsonify({})
    return jsonify(public(u))


@app.post("/api/sessions/<session_id>/points")
def add_points(session_id):
    u = player(session_id)
    if not u:
        return jsonify({"error": "session not found"}), 404

    data = request.get_json(silent=True) or {}
    points = data.get("points")
    if points is None:
        return jsonify({"error": "нужен points"}), 400
    mission_id = data.get("missionId", 0)
    # время присылается в секундах (например, 105), а не строкой "00:01:45"
    delta_time = data.get("deltatime", data.get("deltaTime", 0))
    try:
        delta_time = int(delta_time)
    except (TypeError, ValueError):
        return jsonify({"error": "deltatime должен быть числом секунд"}), 400
    if delta_time < 0:
        return jsonify({"error": "deltatime не может быть отрицательным"}), 400

    u["Points"] += points
    RESULTS.append({"sessionId": session_id, "login": SESSIONS[session_id]["login"],
                    "missionId": mission_id, "points": points, "deltatime": delta_time})
    print(f"[POINTS] sessionId={session_id}: +{points} (missionId={mission_id}, deltatime={delta_time}с) -> Points={u['Points']}", flush=True)
    return jsonify({"result": "points saved", "Points": u["Points"]})


@app.post("/api/account/login")
def account_login():
    data = request.get_json(silent=True) or {}
    session_id = data.get("sessionId")
    if not session_id:
        return jsonify({"error": "нужен sessionId"}), 400

    create_session(session_id)  # сессия могла ещё не стартовать — создаём (анонимную)
    login = data.get("login")
    user = USERS.get(login)
    if user and user["password"] == data.get("password"):
        SESSIONS[session_id]["login"] = login  # теперь сессия залогинена под этим пользователем
        print(f"[LOGIN] ok: {login} -> sessionId={session_id} (UserId={user['UserId']}, Points={user['Points']})", flush=True)
        # server.py сохраняет sessionId из ответа логина, затем читает userId/name/points
        return jsonify({"sessionId": session_id, **public(user)})

    print(f"[LOGIN] fail: login={login!r} sessionId={session_id}", flush=True)
    return jsonify({})


@app.get("/api/results")
def results():
    return jsonify(RESULTS)


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "9001"))
    print(f"[PORTAL] тестовый портал: http://127.0.0.1:{port}/  (игра {GAME_URL} запускается кнопкой)", flush=True)
    app.run(host=host, port=port, debug=False)
