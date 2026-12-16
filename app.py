
from flask import Flask, request, jsonify
import os, requests
app = Flask(__name__)
VERIFY_TOKEN = os.environ.get("ZALO_VERIFY_TOKEN", "newtel123")
OA_TOKEN = os.environ.get("ZALO_OA_ACCESS_TOKEN", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

@app.route("/")
def home():
    return "Newtel OA Backend dang chay - OK"

@app.route("/webhook/zalo-oa", methods=["GET"])
def verify():
    # Zalo goi GET de xac thuc: hub.mode, hub.verify_token, hub.challenge
    mode = request.args.get("hub.mode") or request.args.get("mode")
    token = request.args.get("hub.verify_token") or request.args.get("verify_token")
    challenge = request.args.get("hub.challenge") or request.args.get("challenge")
    if token == VERIFY_TOKEN and challenge:
        return challenge, 200
    # Zalo co khi goi kieu khac: tra ve challenge neu co
    if challenge:
        return challenge, 200
        return """<html><head><meta name="zalo-platform-site-verification" content="SjoX4Ahv3nzKn8KYJ1aq247Jvn-jfJP1C3Cn" /></head><body>There Is No Limit To What You Can Accomplish Using Zalo!</body></html>""", 200

@app.route("/webhook/zalo-oa", methods=["POST"])
def receive():
    data = request.get_json(silent=True) or {}
    print("Nhan tin tu Zalo:", data)
    # O day sau nay se goi Gemini de tra loi, tam thoi chi nhan va tra OK
    return jsonify({"status": "ok"}), 200
@app.route('/zalo_verifier<name>.html')
def zalo_verify_any(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

@app.route('/test123')
def test123():
    return "TEST OK - Render da nhan code moi"

@app.route('/webhook/zalo-oa/zalo_verifier<name>.html')
def zalo_verify_webhook(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
