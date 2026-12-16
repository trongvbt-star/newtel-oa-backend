import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

OA_ID = "2161422880852293776"
VERIFY_TOKEN = "newtel123"

# --- TRANG CHỦ ---
@app.route("/")
def home():
    return "Newtel OA Backend dang chay - OK"

# --- TEST RENDER ĐÃ NHẬN CODE MỚI CHƯA ---
@app.route('/test123')
def test123():
    return "TEST OK - Render da nhan code moi"

# --- FILE XÁC THỰC DOMAIN GỐC - CHỈ TRẢ ĐÚNG 1 CÂU, KHÔNG CÓ THẺ HTML ---
@app.route('/zalo_verifier<name>.html')
def zalo_verify_any(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

# --- FILE XÁC THỰC ĐƯỜNG DẪN WEBHOOK - CHỈ TRẢ ĐÚNG 1 CÂU, KHÔNG CÓ THẺ HTML ---
@app.route('/webhook/zalo-oa/zalo_verifier<name>.html')
def zalo_verify_webhook(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

# --- TRANG WEBHOOK GỐC - PHẢI CÓ THẺ META ĐỂ ZALO ĐỌC ---
# Có cả 2 dòng: không có dấu / cuối và có dấu / cuối
@app.route("/webhook/zalo-oa", methods=["GET"])
@app.route("/webhook/zalo-oa/", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    # Nếu Zalo gọi để xác minh webhook bằng Verify Token thì trả challenge
    if mode == "subscribe" and token == VERIFY_TOKEN and challenge:
        return challenge, 200
    # Nếu Zalo vào để đọc thẻ meta xác thực domain thì trả trang có thẻ meta
    return """<html><head><meta name="zalo-platform-site-verification" content="SjoX4Ahv3nzKn8KYJ1aq247Jvn-jfJP1C3Cn" /></head><body>There Is No Limit To What You Can Accomplish Using Zalo!</body></html>""", 200

# --- NHẬN TIN NHẮN TỪ ZALO ---
@app.route("/webhook/zalo-oa", methods=["POST"])
@app.route("/webhook/zalo-oa/", methods=["POST"])
def webhook_post():
    data = request.get_json(silent=True) or {}
    print("ZALO WEBHOOK:", data)
    return jsonify({"status": "ok"}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
