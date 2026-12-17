import os, requests, unicodedata
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

VERIFY_TOKEN = "newtel123"
OA_ACCESS_TOKEN = os.environ.get("ZALO_OA_ACCESS_TOKEN", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
STAFF_IDS = [x.strip() for x in os.environ.get("STAFF_ZALO_IDS", "").split(",") if x.strip()]

# Che do Agent mac dinh doc tu Render Environment AGENT_MODE, neu khong co thi la gemini
# gemini = AI thong minh, mau = mau da huan luyen, off = tat Agent
AGENT_MODE = os.environ.get("AGENT_MODE", "gemini").strip().lower()

CONVERSATIONS = []
LEADS = []
DA_XU_LY = set()

def bo_dau(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn').replace('đ','d')

def khach_muon_mua(text):
    t = bo_dau(text)
    for tu in ["gia han", "lam moi", "cks moi", "chu ky so moi", "muon mua", "mua", "bao gia", "tu van", "dang ky", "can lam", "lam chu ky", "gia bao nhieu", "bao nhieu tien"]:
        if tu in t:
            return True
    return False

def mau_cung(text):
    t = bo_dau(text)
    if 'gia han' in t:
        return "Da em gui Anh/Chi bang gia gia han da gom VAT, khong tinh phi Token: 1 nam 1.251.818d, 2 nam 2.152.145d, 3 nam 2.856.109d. Gia han som duoc cong don thoi gian con lai a. Anh/Chi muon gia han goi may nam de em lam thu tuc cho minh a?"
    if 'cks moi' in t or 'lam moi' in t or 'chu ky so moi' in t:
        return "Da em gui Anh/Chi bang gia CKS moi da gom VAT: 6 thang 962.182d gom 500.000d Token, 1 nam 1.791.818d gom Token, 2 nam 2.692.145d gom Token, 3 nam 3.052.473d mien phi Token. Anh/Chi lam cho cong ty moi hay cong ty da hoat dong roi a?"
    if 'hoa don' in t:
        return "Da em chao Anh/Chi a. Anh/Chi chup giup em anh chup man hinh loi khi ky hoa don de em kiem tra giup minh nhe. Anh/Chi dang ky tren phan mem hoa don nao a?"
    if 'thue' in t or 'bhxh' in t:
        return "Da em chao Anh/Chi a. Anh/Chi chup giup em anh loi khi nop thue/BHXH nhe. Anh/Chi cho em hoi chung thu cua minh con han khong a?"
    return "Da em chao Anh/Chi a, em la tro ly Newtel Telecom. Anh/Chi mo ta giup em loi dang gap + chup anh man hinh loi de em kiem tra nhanh nhe. Anh/Chi dang can ky gap ho so nao a?"

def goi_gemini(cau_khach):
    if not GEMINI_KEY:
        print("GEMINI: CHUA CO KEY")
        return None
    prompt = (
        "Ban la nhan vien tu van that cua Newtel Telecom, ten la Mai. Noi chuyen tu nhien nhu nguoi that dang nhan Zalo, dung noi nhu chatbot, dung lap lai cau chao o moi tin nhan.\n"
        "Neu khach vua nhan tiep, hay tra loi tiep mach cau chuyen do, dung chao lai tu dau. Xung ho Anh/Chi, ngan gon, moi tin chi hoi toi da 1 cau.\n"
        "Bang gia CKS moi da gom VAT: 6 thang 962.182d gom 500.000d Token, 1 nam 1.791.818d gom Token, 2 nam 2.692.145d gom Token, 3 nam 3.052.473d mien phi Token.\n"
        "Gia han da gom VAT: 1 nam 1.251.818d, 2 nam 2.152.145d, 3 nam 2.856.109d, gia han som cong don thoi gian con lai.\n"
        "Quy trinh: can CCCD goc nguoi dai dien + DKKD day du, cam CKS, gui ID + mat khau UltraViewer de ky ho so.\n"
        "Neu khach muon mua / gia han / bao gia: tra loi gia xong thi noi 'De em chuyen cho ban ho tro lien he truc tiep cho minh a'.\n"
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

def chuyen_tiep_cho_nhan_vien(user_id, cau_khach, cau_tra_loi):
    LEADS.append({"user": user_id, "q": cau_khach, "a": cau_tra_loi})
    print("LEAD MOI - KHACH MUON MUA:", user_id, cau_khach)
    thong_bao = "KHACH MOI CAN TU VAN MUA CKS\nKhach ID: " + str(user_id) + "\nKhach nhan: " + cau_khach + "\nAgent da tra loi: " + cau_tra_loi
    for staff_id in STAFF_IDS:
        if staff_id != user_id:
            send_to_zalo(staff_id, thong_bao)

@app.route("/")
def home():
    return "Newtel OA Backend dang chay - OK - AGENT_MODE=" + AGENT_MODE

@app.route('/test123')
def test123():
    return "TEST OK"

@app.route('/zalo_verifier<name>.html')
def v1(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

@app.route('/webhook/zalo-oa/zalo_verifier<name>.html')
def v2(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

# API de web admin doc va doi che do Agent that
@app.route("/api/settings", methods=["GET"])
def get_settings():
    return jsonify({"agent_mode": AGENT_MODE})

@app.route("/api/settings", methods=["POST"])
def set_settings():
    global AGENT_MODE
    data = request.get_json(silent=True) or {}
    mode = str(data.get("agent_mode", "")).strip().lower()
    if mode in ["gemini", "mau", "off"]:
        AGENT_MODE = mode
        print("DA DOI AGENT_MODE THANH:", AGENT_MODE)
        return jsonify({"status": "ok", "agent_mode": AGENT_MODE})
    return jsonify({"status": "error", "message": "Che do khong dung, chi gemini / mau / off"}), 400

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
    print("AGENT_MODE HIEN TAI:", AGENT_MODE)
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
                # TAT AGENT: chi luu tin, khong tra loi tu dong, de nhan vien tra loi tay
                if AGENT_MODE == "off":
                    print("AGENT DANG TAT - CHI LUU TIN, KHONG TRA LOI")
                    CONVERSATIONS.append({"user": sender, "q": msg, "a": "(Agent dang tat - cho nhan vien tra loi)"})
                    if khach_muon_mua(msg):
                        chuyen_tiep_cho_nhan_vien(sender, msg, "(Agent dang tat)")
                    return jsonify({"status": "ok"}), 200
                # MAU DA HUAN LUYEN: dung mau cung, khong goi Gemini, tiet kiem token
                elif AGENT_MODE == "mau":
                    answer = mau_cung(msg)
                # AI THONG MINH: chi goi Gemini
                else:
                    answer = goi_gemini(msg)
                    if not answer:
                        answer = "Da Anh/Chi doi em 1 chut nhe, em dang kiem tra lai thong tin nay cho minh a."
                print("AGENT ANSWER:", answer)
                CONVERSATIONS.append({"user": sender, "q": msg, "a": answer})
                send_to_zalo(sender, answer)
                if khach_muon_mua(msg):
                    chuyen_tiep_cho_nhan_vien(sender, msg, answer)
    except Exception as e:
        print("WEBHOOK ERROR:", e)
    return jsonify({"status": "ok"}), 200

@app.route("/api/conversations")
def api_conversations():
    return jsonify(CONVERSATIONS)

@app.route("/api/leads")
def api_leads():
    return jsonify(LEADS)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
