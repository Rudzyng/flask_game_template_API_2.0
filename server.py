"""
Минимальный тестовый клиент API портала Рудзынг.рф

"""
import os

import requests
from flask import Flask, jsonify, request, session, redirect
# официальный адрес рудзынг.рф
HOST = "https://xn--c1abjyms2d.xn--p1ai:9000"
SERVER_URI = "https://xn--c1abjyms2d.xn--p1ai:9001/api"

# получениt адреса сервера, который запустил игру
def get_api_url():
    global HOST
    HOST = request.host.split(':')[0]
    return f"{request.scheme}://{HOST}:9001/api"


app = Flask(__name__)
app.json.ensure_ascii = False
app.secret_key = os.environ.get("SECRET_KEY", "test-api-secret")  # для cookie-сессии

#  получить из запроса всю информацию о пользователе
def user_info(session_id, response):
    # успешный ответ портала
    if response.status_code != 200:
        return None

    data = response.json()
    # сохранить информацию о пользователе локально в браузере
    if "sessionId" in data:
        session["session_id"] = data["sessionId"]
        session_id = session["session_id"]
    # пользователь залогинен
    if data:
        user_id = data["userId"]
        name = data["name"]
        points = data["points"]
        text_HTML = f"""
            <body style="background: #fff;">
            <p>idsession={session_id} </p>
            <p>Игрок: {name} (ID: {user_id})</p>
            <p>Очки: <b>{points}</b></p>
            <a href="/add-points">Добавить +3 очка</a>
        """
        return text_HTML
    return None

# запуск игры сервером, сохранение данных для связи с ним
@app.route("/start")
def start():
    # определение адреса сервера, для запуска тестирования и песочницы
    global SERVER_URI
    SERVER_URI = get_api_url()
    print(SERVER_URI)
    # Игра вызывается такой строкой {GameUrl}/start?sessionId={sessionId}
    session_id = request.args.get("sessionId")
    print(f"start {session_id}")
    session["session_id"] = session_id
    print("save sessionId in session")
    return redirect("index")

# запуск игры, тут должно быть меню выбора уровня/миссии
@app.route("/")
@app.route("/index")
def index():
    print("index")
    session_id = session["session_id"]
    response = requests.get(f"{SERVER_URI}/sessions/{session_id}")
    info = user_info(session_id, response)
    if info:
        return info
    return ''''
       <body style="background: #fff;">
        <p> Пользователь не авторизован. Он может играть, но баллы начисляться не будут. </p> <a href="/login">Начислить баллы (залогиниться)</a>
    '''
# начисление баллов авторизованному пользователю
@app.route("/add-points")
def add_points():
    session_id = session["session_id"]
    requests.post(
        f"{SERVER_URI}/sessions/{session_id}/points",
        json={"missionId":1, "points": 3, "deltatime": 105}
    )
    return redirect("/index")

# авторизация пользователя
@app.route("/login", methods=["GET", "POST"])
def login():
    session_id = session["session_id"]
    # ввод логина и пароля
    if request.method == "GET":
        text_HTML = """
              <body style="background: #fff;">
              <form method="post">
                <input type="text" name="login" placeholder="Логин" required><br><br>
                <input type="password" name="password" placeholder="Пароль" required><br><br>
                <button type="submit">Войти</button>
              </form>
              """
        return text_HTML
    # получение информации о входе
    if request.method == "POST":
        response = requests.post(
            f"{SERVER_URI}/account/login",
            json={"sessionId": session_id,
                  "login": request.form.get("login"),
                  "password": request.form.get("password")})
        info = user_info(session_id, response)
        if info:
            # пользователь вошел
            return info
        # пользователь НЕ вошел
        return f'''
            <body style="background: #fff;">
            <p> Такого пользователя нет </p> <a href="{HOST}:9000/Account/Login">Зарегистрироваться на портале</a>
        '''

# чтобы тестировать авторизацию на локальном компе используйте данные
# login - chert, password - 123, UserId - 1, Name - Вася
# login - test, password - 123, UserId - 2, Name - Ломатель

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=True)
