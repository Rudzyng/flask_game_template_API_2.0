"""
Минимальный тестовый сервер API портала (заглушка) — для проверки server.py.

Запуск:  python testAPIserver.py      (http://127.0.0.1:9001/api)
Порт/хост: переменные окружения PORT (9001) и HOST (0.0.0.0).

Эндпоинты портала:
  GET/POST /api/start?sessionId=<id>     — старт сессии: сохраняет sessionId, генерирует UserId, Name, Points
  GET  /api/sessions/<sessionId>         — инфо об игроке; {} если сессия не создана
  POST /api/sessions/<sessionId>/points  — увеличить очки {"missionId", "points", "deltaTime"}
  POST /api/account/login                — {"sessionId", "login", "password"} -> {"result": "user exist"} / {"result": "not user"}
  GET  /api/results                      — история начислений (для проверки)

Тестовые пользователи (login / password):  student / 123,  teacher / 123
"""
import itertools
import os
import re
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
    "student": {"password": "123", "UserId": 1, "Name": "Игрок", "Points": 0},
    "teacher": {"password": "123", "UserId": 2, "Name": "Учитель", "Points": 0},
}
# sessionId -> {"login": None | логин, "UserId", "Name", "Points"} — гость, пока не залогинился
SESSIONS = {}
RESULTS = []
_guest_ids = itertools.count(1001)


def create_session(session_id: str) -> dict:
    """Создать сессию с сгенерированными UserId, Name, Points (если её ещё нет)."""
    if session_id not in SESSIONS:
        uid = next(_guest_ids)
        SESSIONS[session_id] = {"login": None, "UserId": uid, "Name": f"Гость {uid}", "Points": 0}
        print(f"[START] sessionId={session_id} -> UserId={uid} Name='Гость {uid}' Points=0", flush=True)
    return SESSIONS[session_id]


def player(session_id: str):
    """Текущие данные игрока сессии: из USERS, если залогинен, иначе из самой сессии."""
    s = SESSIONS.get(session_id)
    if not s:
        return None
    return USERS[s["login"]] if s["login"] else s


def public(u: dict) -> dict:
    return {"UserId": u["UserId"], "Name": u["Name"], "Points": u["Points"]}


@app.get("/")
def index():
    """Главная страница тестового портала: кнопка запуска игры."""
    return """
    <!doctype html>
    <html lang="ru">
    <head><meta charset="utf-8"><title>Тестовый портал</title></head>
    <body style="font-family: sans-serif; padding: 40px;">
        <form action="/launch" method="get">
            <button type="submit" style="font-size: 20px; padding: 10px 24px; cursor: pointer;">Запустить игру</button>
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
    """Запустить игру, сгенерировать sessionId и отправить браузер в игру: {GameUrl}/start?sessionId=..."""
    start_game()
    if not game_is_running():
        return "Не удалось запустить server.py", 500

    session_id = uuid.uuid4().hex[:8]
    create_session(session_id)  # портал сам сохраняет сессию и генерирует игрока
    url = f"{GAME_URL}/start?sessionId={session_id}"
    print(f"[LAUNCH] sessionId={session_id} -> {url}", flush=True)
    return redirect(url)


@app.route("/api/start", methods=["GET", "POST"])
def start():
    data = request.get_json(silent=True) or {}
    session_id = request.args.get("sessionId") or data.get("sessionId") or request.form.get("sessionId")
    if not session_id:
        return jsonify({"error": "нужен sessionId"}), 400
    return jsonify(public(create_session(session_id)))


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
    delta_time = str(data.get("deltaTime") or "00:00:00")
    if not re.fullmatch(r"\d{2}:\d{2}:\d{2}", delta_time):
        return jsonify({"error": "deltaTime должен быть строкой HH:MM:SS"}), 400

    u["Points"] += points
    RESULTS.append({"sessionId": session_id, "login": SESSIONS[session_id]["login"],
                    "missionId": mission_id, "points": points, "deltaTime": delta_time})
    print(f"[POINTS] sessionId={session_id}: +{points} (missionId={mission_id}, deltaTime={delta_time}) -> Points={u['Points']}", flush=True)
    return jsonify({"result": "points saved", "Points": u["Points"]})


@app.post("/api/account/login")
def account_login():
    data = request.get_json(silent=True) or {}
    session_id = data.get("sessionId")
    if not session_id:
        return jsonify({"error": "нужен sessionId"}), 400

    create_session(session_id)  # сессия могла ещё не стартовать — создаём
    login = data.get("login")
    user = USERS.get(login)
    if user and user["password"] == data.get("password"):
        SESSIONS[session_id]["login"] = login
        print(f"[LOGIN] {login} -> sessionId={session_id} (UserId={user['UserId']}, Points={user['Points']})", flush=True)
        return jsonify({"result": "user exist"})

    print(f"[LOGIN] fail: login={login!r} sessionId={session_id}", flush=True)
    return jsonify({"result": "not user"})


@app.get("/api/results")
def results():
    return jsonify(RESULTS)


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "9001"))
    print(f"[PORTAL] тестовый портал: http://127.0.0.1:{port}/  (игра {GAME_URL} запускается кнопкой)", flush=True)
    app.run(host=host, port=port, debug=False)
