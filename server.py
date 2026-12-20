"""
Минимальный тестовый клиент API портала Рудзынг.рф

"""
import os

import requests
from flask import Flask, jsonify, request, session, redirect

#для локального тестирования игры
SERVER_URI = "http://127.0.0.1:9001/api"

#для тестового сервера на универском сервере
SERVER_URI = "http://10.29.0.100:9001/api"

app = Flask(__name__)
app.json.ensure_ascii = False
app.secret_key = os.environ.get("SECRET_KEY", "test-api-secret")  # для cookie-сессии

def user_info(session_id, response):
    # успешный ответ портала
    if response.status_code != 200:
        return None

    data = response.json()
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


@app.route("/start")
def start():
    #Игра вызывается такой строкой {GameUrl}/start?sessionId={sessionId}
    session_id = request.args.get("sessionId")
    print(f"start {session_id}")
    session["session_id"] = session_id
    print("save sessionId in session")
    return redirect("index")


@app.route("/add-points")
def add_points():
    session_id = session["session_id"]
    requests.post(
        f"{SERVER_URI}/sessions/{session_id}/points",
        json={"missionId":1, "points": 3, "deltatime": 105}
    )
    return redirect("/index")

@app.route("/login", methods=["GET", "POST"])
def login():
    session_id = session["session_id"]
    if request.method == "POST":
        response = requests.post(
            f"{SERVER_URI}/account/login",
            json={"sessionId": session_id,
                  "login": request.form.get("login"),
                  "password": request.form.get("password")})
        info = user_info(session_id, response)
        if info:
            return info
        return '''
            <body style="background: #fff;">
            <p> Такого пользователя нет </p> <a href="#">Зарегистрироваться на портале</a>
        '''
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







if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=True)
