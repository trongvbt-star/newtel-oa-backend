import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

VERIFY_TOKEN = "newtel123"
OA_ACCESS_TOKEN = os.environ.get("ZALO_OA_ACCESS_TOKEN", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

# Lưu tạm hội thoại trong bộ nhớ Render (để test)
CONVERSATIONS = []

def classify_and_answer(text):
    t = text.lower()
    # Bỏ dấu đơn giản
    import unicodedata
    t2 = ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn').replace('đ','d')
    if 'hoa don' in t2 or 'ky' in t2 and 'hoa' in t2:
        return "Dạ em chào Anh/Chị ạ. Anh/Chị chụp giúp em ảnh chụp màn hình lỗi khi ký hoá đơn để em kiểm tra giúp mình nhé. Anh/Chị đang ký trên phần mềm hoá đơn nào ạ?"
    if 'thue' in t2 or 'bhxh' in t2:
        return "Dạ em chào Anh/Chị ạ. Anh/Chị chụp giúp em ảnh lỗi khi nộp thuế/BHXH nhé. Anh/Chị cho em hỏi chứng thư của mình còn hạn không ạ?"
    if 'gia han' in t2:
        return "Dạ em gửi Anh/Chị bảng giá gia hạn đã gồm VAT, không tính phí Token: 1 năm 1.251.818đ, 2 năm 2.152.145đ, 3 năm 2.856.109đ. Gia hạn sớm được cộng dồn thời gian còn lại ạ. Anh/Chị muốn gia hạn gói mấy năm để em làm thủ tục cho mình ạ?"
    if 'cks moi' in t2 or 'lam moi' in t2 or 'chu ky so moi' in t2:
        return "Dạ em gửi Anh/Chị bảng giá CKS mới đã gồm VAT: 6 tháng 962.182đ gồm 500.000đ Token, 1 năm 1.791.818đ gồm Token, 2 năm 2.692.145đ gồm Token, 3 năm 3.052.473đ miễn phí Token. Anh/Chị làm cho công ty mới hay công ty đã hoạt động rồi ạ?"
    if 'quen' in t2 and 'mat khau' in t2:
        return "Dạ mật khẩu CKS do Anh/Chị đặt, bên em không reset từ xa được để đảm bảo an toàn ạ. Anh/Chị thử lại mật khẩu cũ giúp em nhé. Anh/Chị còn nhớ mật khẩu mình đã đặt không ạ?"
    if 'xoa' in t2:
        return "Dạ em hướng dẫn Anh/Chị xóa chứng thư hết hạn trên USB nhé. Anh/Chị cho em hỏi mình dùng Token của Newtel-CA đúng không ạ?"
    if 'giay to' in t2 or 'cccd' in t2 or 'dkkd' in t2:
        return "Dạ để làm/gia hạn, Anh/Chị gửi giúp em CCCD gốc của người đại diện pháp luật + DKKD đầy đủ ạ. Sau đó Anh/Chị cắm CKS và gửi giúp em ID + mật khẩu UltraViewer để nhân viên ký hồ sơ điện tử cho mình nhé. Anh/Chị tiện gửi giấy tờ lúc nào ạ?"
    return "Dạ em chào Anh/Chị ạ, em là trợ lý Newtel Telecom. Anh/Chị mô tả giúp em lỗi đang gặp + chụp ảnh màn hình lỗi để em kiểm tra nhanh nhé. Anh/Chị đang cần ký gấp hồ sơ nào ạ?"

def send_to_zalo(user_id, text):
    if not OA_ACCESS_TOKEN:
        print("CHUA CO OA_ACCESS_TOKEN - khong gui duoc")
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
def zalo_verify_any(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

@app.route('/webhook/zalo-oa/zalo_verifier<name>.html')
def zalo_verify_webhook(name):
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
        event = data.get("event_name", "")
        if event == "user_send_text":
            sender = data.get("sender", {}).get("id", "")
            msg = data.get("message", {}).get("text", "")
            if sender and msg:
                answer = classify_and_answer(msg)
                CONVERSATIONS.append({"user": sender, "q": msg, "a": answer})
                print("AGENT ANSWER:", answer)
                send_to_zalo(sender, answer)
    except Exception as e:
        print("WEBHOOK ERROR:", e)
    return jsonify({"status": "ok"}), 200

@app.route("/api/conversations")
def api_conversations():
    return jsonify(CONVERSATIONS)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
