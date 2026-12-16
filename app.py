import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

OA_ID = "2161422880852293776"
VERIFY_TOKEN = "newtel123"

# --- TRANG CHỦ - TEST BACKEND CÓ CHẠY KHÔNG ---
@app.route("/")
def home():
    return "Newtel OA Backend dang chay - OK"

# --- TEST RENDER ĐÃ NHẬN CODE MỚI CHƯA ---
@app.route('/test123')
def test123():
    return "TEST OK - Render da nhan code moi"

# --- CHỖ 1: THAY Ở ĐÂY - XÁC THỰC DOMAIN GỐC ---
# Cũ là: return "There Is No Limit..."
# Mới là: return cả trang HTML có thẻ meta
@app.route('/zalo_verifier<name>.html')
def zalo_verify_any(name):
    return """<html><head><meta name="zalo-platform-site-verification" content="SjoX4Ahv3nzKn8KYJ1aq247Jvn-jfJP1C3Cn" /></head><body>There Is No Limit To What You Can Accomplish Using Zalo!</body></html>"""

# --- CHỖ 2: THAY Ở ĐÂY - XÁC THỰC ĐƯỜNG DẪN WEBHOOK ---
# Cũ là: return "There Is No Limit..."
# Mới là: return cả trang HTML có thẻ meta
@app.route('/webhook/zalo-oa/zalo_verifier<name>.html')
def zalo_verify_webhook(name):
    return """<html><head><meta name="zalo-platform-site-verification" content="SjoX4Ahv3nzKn8KYJ1aq247Jvn-jfJP1C3Cn" /></head><body>There Is No Limit To What You Can Accomplish Using Zalo!</body></html>"""

# --- CHỖ 3: THAY Ở ĐÂY - TRANG WEBHOOK GỐC, ĐỂ ZALO ĐỌC THẺ META ---
# Cũ là: return "OK - Webhook Newtel dang chay..."
# Mới là: return cả trang HTML có thẻ meta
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

@app.route("/webhook/zalo-oa", methods=["POST"])
@app.route("/webhook/zalo-oa/", methods=["POST"])
def webhook_post():
    data = request.get_json(silent=True) or {}
    print("ZALO WEBHOOK:", data)
    return jsonify({"status": "ok"}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
