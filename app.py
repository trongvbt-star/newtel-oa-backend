import os, requests, unicodedata
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

VERIFY_TOKEN = "newtel123"
OA_ACCESS_TOKEN = os.environ.get("ZALO_OA_ACCESS_TOKEN", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

CONVERSATIONS = []
DA_XU_LY = set()

def bo_dau(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn').replace('đ','d')

def goi_gemini(cau_khach):
    if not GEMINI_KEY:
        print("GEMINI: CHUA CO KEY")
        return None
    prompt = (
        "Ban la nhan vien tu van that cua Newtel Telecom, ten la Mai. Noi chuyen tu nhien nhu nguoi that dang nhan Zalo, dung noi nhu chatbot, dung lap lai cau chao 'Da em chao Anh/Chi a, em la tro ly...' o moi tin nhan.\n"
        "Neu khach vua nhan tiep, hay tra loi tiep mach cau chuyen do, dung chao lai tu dau. Xung ho Anh/Chi, ngan gon, moi tin chi hoi toi da 1 cau.\n"
        "Dung dung cau mau cung. Viet cau moi theo dung y khach vua nhan.\n"
        "Bang gia CKS moi da gom VAT: 6 thang 962.182d gom 500.000d Token, 1 nam 1.791.818d gom Token, 2 nam 2.692.145d gom Token, 3 nam 3.052.473d mien phi Token.\n"
        "Gia han da gom VAT: 1 nam 1.251.818d, 2 nam 2.152.145d, 3 nam 2.856.109d, gia han som cong don thoi gian con lai.\n"
        "Quy trinh: can CCCD goc nguoi dai dien + DKKD day du, cam CKS, gui ID + mat khau UltraViewer de ky ho so.\n"
        "Khach vua nhan: " + cau_khach + "\n"
        "Ban tra loi:"
    )
    for model in ["gemini-3.5-flash-lite", "gemini-3.8-flash"]:
        try:
            url = "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent?key=" + GEMINI_KEY
            r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=25)
            print("GEMINI " + model + " RESULT:", r.status_code, r.text[:500])
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            print("GEMINI " + model + " ERROR:", e)
    return None

def send_to_zalo(user_id, text):
    if not OA_ACCESS_TOKEN:
        print("CHUA CO OA_ACCESS_TOKEN")
        return
    url = "https://openapi.zalo.me/v3.0/oa/message/cs"
    headers = {"Content-Type": "application/json", "access_token": OA_ACCESS_TOKEN}
    payload = {"recipient": {"user_id": user_id}, "message": {"text": text}}
    r = requests.post(url, json=payload, headers=headers, timeout=15)
    print("SEND ZALO RESULT:", r.status_code, r.text[:500])

@app.route("/")
def home():
    return "Newtel OA Backend dang chay - OK"

@app.route('/test123')
def test123():
    return "TEST OK"

@app.route('/zalo_verifier<name>.html')
def v1(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

@app.route('/webhook/zalo-oa/zalo_verifier<name>.html')
def v2(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

@app.route("/webhook/zalo-oa", methods=["GET"])
@app.route("/webhook/zalo-oa/", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN and challenge:
        return challenge, 200
    return """<html><head><meta name="zalo-platform-site-verification" content="SjoX4Ahv3nzKn8KYJ1aq247Jvn-jfJP1C3Cn" /></head><body>There Is No Limit To What You Can Accomplish Using Zalo!</body></html>""", 200

@app.route("/webhook/zalo-oa", methods=["POST"])
@app.route("/webhook/zalo-oa/", methods=["POST"])
def webhook_post():
    data = request.get_json(silent=True) or {}
    print("ZALO WEBHOOK:", data)
    try:
        if data.get("event_name") == "user_send_text":
            sender = data.get("sender", {}).get("id", "")
            msg = data.get("message", {}).get("text", "")
            msg_id = data.get("message", {}).get("msg_id", "") or (sender + "|" + msg)
            if msg_id in DA_XU_LY:
                print("BO QUA TIN TRUNG:", msg_id)
                return jsonify({"status": "ok"}), 200
            DA_XU_LY.add(msg_id)
            if sender and msg:
                answer = goi_gemini(msg)
                if not answer:
                    answer = "Da Anh/Chi doi em 1 chut nhe, em dang kiem tra lai thong tin nay cho minh a."
                print("AGENT ANSWER:", answer)
                CONVERSATIONS.append({"user": sender, "q": msg, "a": answer})
                send_to_zalo(sender, answer)
    except Exception as e:
        print("WEBHOOK ERROR:", e)
    return jsonify({"status": "ok"}), 200

@app.route("/api/conversations")
def api_conversations():
    return jsonify(CONVERSATIONS)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
