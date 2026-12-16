import os, requests, unicodedata
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

VERIFY_TOKEN = "newtel123"
OA_ACCESS_TOKEN = os.environ.get("ZALO_OA_ACCESS_TOKEN", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

# Lưu hội thoại trong RAM để web admin lấy về hiển thị Tổng quan + Hội thoại
CONVERSATIONS = []
# Nhớ msg_id đã xử lý để chống Zalo gửi trùng 3 lần
DA_XU_LY = set()

def bo_dau(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn').replace('đ','d')

def mau_cung(text):
    t = bo_dau(text)
    if 'gia han' in t:
        return "Dạ em gửi Anh/Chị bảng giá gia hạn đã gồm VAT, không tính phí Token: 1 năm 1.251.818đ, 2 năm 2.152.145đ, 3 năm 2.856.109đ. Gia hạn sớm được cộng dồn thời gian còn lại ạ. Anh/Chị muốn gia hạn gói mấy năm để em làm thủ tục cho mình ạ?"
    if 'cks moi' in t or 'lam moi' in t or 'chu ky so moi' in t:
        return "Dạ em gửi Anh/Chị bảng giá CKS mới đã gồm VAT: 6 tháng 962.182đ gồm 500.000đ Token, 1 năm 1.791.818đ gồm Token, 2 năm 2.692.145đ gồm Token, 3 năm 3.052.473đ miễn phí Token. Anh/Chị làm cho công ty mới hay công ty đã hoạt động rồi ạ?"
    if 'hoa don' in t:
        return "Dạ em chào Anh/Chị ạ. Anh/Chị chụp giúp em ảnh chụp màn hình lỗi khi ký hoá đơn để em kiểm tra giúp mình nhé. Anh/Chị đang ký trên phần mềm hoá đơn nào ạ?"
    if 'thue' in t or 'bhxh' in t:
        return "Dạ em chào Anh/Chị ạ. Anh/Chị chụp giúp em ảnh lỗi khi nộp thuế/BHXH nhé. Anh/Chị cho em hỏi chứng thư của mình còn hạn không ạ?"
    if 'quen' in t and 'mat khau' in t:
        return "Dạ mật khẩu CKS do Anh/Chị đặt, bên em không reset từ xa được để đảm bảo an toàn ạ. Anh/Chị thử lại mật khẩu cũ giúp em nhé. Anh/Chị còn nhớ mật khẩu mình đã đặt không ạ?"
    if 'xoa' in t:
        return "Dạ em hướng dẫn Anh/Chị xóa chứng thư hết hạn trên USB nhé. Anh/Chị cho em hỏi mình dùng Token của Newtel-CA đúng không ạ?"
    if 'cccd' in t or 'dkkd' in t or 'giay to' in t:
        return "Dạ để làm/gia hạn, Anh/Chị gửi giúp em CCCD gốc của người đại diện pháp luật + DKKD đầy đủ ạ. Sau đó Anh/Chị cắm CKS và gửi giúp em ID + mật khẩu UltraViewer để nhân viên ký hồ sơ điện tử cho mình nhé. Anh/Chị tiện gửi giấy tờ lúc nào ạ?"
    return "Dạ em chào Anh/Chị ạ, em là trợ lý Newtel Telecom. Anh/Chị mô tả giúp em lỗi đang gặp + chụp ảnh màn hình lỗi để em kiểm tra nhanh nhé. Anh/Chị đang cần ký gấp hồ sơ nào ạ?"

def goi_gemini(cau_khach):
    if not GEMINI_KEY:
        print("GEMINI: CHUA CO KEY")
        return None
    prompt = (
        prompt = (
    "Bạn là nhân viên tư vấn thật của Newtel Telecom, tên là Mai. Nói chuyện tự nhiên như người thật đang nhắn Zalo, đừng nói như chatbot, đừng lặp lại câu chào 'Dạ em chào Anh/Chị ạ, em là trợ lý...' ở mọi tin nhắn.\n"
    "Nếu khách vừa nhắn tiếp, hãy trả lời tiếp mạch câu chuyện đó, đừng chào lại từ đầu. Xưng hô Anh/Chị, ngắn gọn, mỗi tin chỉ hỏi tối đa 1 câu.\n"
    "Đừng dùng câu mẫu cứng. Viết câu mới theo đúng ý khách vừa nhắn.\n"
    "Bảng giá CKS mới đã gồm VAT: 6 tháng 962.182đ gồm 500.000đ Token, 1 năm 1.791.818đ gồm Token, 2 năm 2.692.145đ gồm Token, 3 năm 3.052.473đ miễn phí Token.\n"
    "Gia hạn đã gồm VAT: 1 năm 1.251.818đ, 2 năm 2.152.145đ, 3 năm 2.856.109đ, gia hạn sớm cộng dồn thời gian còn lại.\n"
    "Quy trình: cần CCCD gốc người đại diện + DKKD đầy đủ, cắm CKS, gửi ID + mật khẩu UltraViewer để ký hồ sơ.\n"
    f"Khách vừa nhắn: {cau_khach}\n"
    "Bạn trả lời:"
)
    )
    # Thử 2 model, model đầu bận (503) thì thử model sau. Timeout 8 giây để Zalo không gửi lại 3 lần.
    for model in ["gemini-3.5-flash-lite", "gemini-3.8-flash"]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}"
            r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=25)
            print(f"GEMINI {model} RESULT:", r.status_code, r.text[:500])
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            print(f"GEMINI {model} ERROR:", e)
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
            # Chống Zalo gửi trùng 3 lần
            if msg_id in DA_XU_LY:
                print("BO QUA TIN TRUNG:", msg_id)
                return jsonify({"status": "ok"}), 200
            DA_XU_LY.add(msg_id)
            if sender and msg:
                t = bo_dau(msg)
                if 'nhan duoc' in t or 'da nhan' in t or 'cam on' in t or 'cam on' in t or t.strip() == 'ok':
                    answer = "Dạ em cảm ơn Anh/Chị ạ. Anh/Chị cần hỗ trợ gì thêm về chữ ký số thì cứ nhắn em nhé. Anh/Chị đang cần gia hạn hay làm mới ạ?"
                else:
                    answer = goi_gemini(msg)
if not answer:
    # Chỉ AI trả lời: Gemini lỗi thì không gửi mẫu cứng, chỉ báo khách đợi 1 chút
    answer = "Dạ Anh/Chị đợi em 1 chút nhé, em đang kiểm tra lại thông tin này cho mình ạ."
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
