"""
Минимальный тестовый клиент API портала (http://10.29.0.100:9001/api).

Запуск:  python server.py
Адрес:   http://10.29.0.100:9001/api
Базовый URL API берётся из переменной окружения BASE_URL (или ?base=... в запросе).

Эндпоинты тестера:
  GET  /start?sessionId=<id>    — эндпоинт игры: портал передаёт sessionId, он сохраняется
  GET  /sessions                — sessionId, сохранённый для этого клиента (cookie-сессия)
  GET  /sessions/<sessionId>    — инфо об игроке ("current" = сохранённый из /start)
  POST /sessions/<sessionId>/points — начисление баллов
  POST /account/login           — вход по логину/паролю портала
  POST /request                 — произвольный запрос: {"method", "path", "body"}

Тело POST-запросов — обычный JSON-словарь со значениями.
Ответ всегда: {"url", "status", "response"}.
"""
import os
from datetime import datetime

import requests
from flask import Flask, jsonify, request, session, redirect

#SERVER_URI = "http://10.29.0.100:9001/api"
SERVER_URI = "http://127.0.0.1:9001"
app = Flask(__name__)
app.json.ensure_ascii = False
app.secret_key = os.environ.get("SECRET_KEY", "test-api-secret")  # для cookie-сессии

@app.route("/")
@app.route("/index")
def index():
    session_id = session["session_id"]
    response = requests.get(f"{SERVER_URI}/api/sessions/{session_id}")
    if response.status_code != 200:
        return "Сервер не запущен"

    data = response.json()

    user_id = data["UserId"]
    name = data["Name"]
    points = data["Points"]
    text_HTML = f"""
        <p>idsession={session_id} </p>
        <p>Игрок: {name} (ID: {user_id})</p>
        <p>Очки: <b>{points}</b></p>
        <a href="/add-points">Добавить +10 очков</a>
        """
    return text_HTML

@app.route("/start")
def start():
    """Эндпоинт игры: {GameUrl}/start?sessionId={sessionId} — сохраняем id и отдаём игрока."""
    session_id = request.args.get("sessionId")
    if not session_id:
        return jsonify({"error": "нужен sessionId: /start?sessionId=..."}), 400
    session["session_id"] = session_id
    return redirect("index")

@app.route("/add-points")
def add_points():
    session_id = session["session_id"]
    # Отправляем запрос на добавление очков на портал
    requests.post(
        f"{SERVER_URI}/api/sessions/{session_id}/points",
        json={"points": 10}
    )

    return redirect("/index")


# @app.post("/account/login")
# def account_login():
#     payload = {"sessionId": last_session(), "login": "", "password": "", **(request.get_json(silent=True) or {})}
#     return send("POST", "account/login", payload)
#


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=True)
