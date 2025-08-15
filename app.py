from flask import Flask, request, jsonify
import json, os, aiohttp, asyncio, binascii, requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

app = Flask(__name__)
ACCOUNTS_FILE = 'accounts.json'


KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

def load_accounts():
    if os.path.exists(ACCOUNTS_FILE):
        with open(ACCOUNTS_FILE) as f:
            return json.load(f)
    return {}

def encrypt_data(plain_text):
    if isinstance(plain_text, str):
        plain_text = bytes.fromhex(plain_text)
    cipher = AES.new(KEY, AES.MODE_CBC, IV)
    cipher_text = cipher.encrypt(pad(plain_text, AES.block_size))
    return cipher_text.hex()

def encode_id(number):
    number = int(number)
    encoded_bytes = []
    while True:
        byte = number & 0x7F
        number >>= 7
        if number:
            byte |= 0x80
        encoded_bytes.append(byte)
        if not number:
            break
    return bytes(encoded_bytes).hex()

async def fetch_token(session, uid, password):
    url = f"https://panel-jwt-token.vercel.app/get_token?uid={uid}&password={password}"
    try:
        async with session.get(url, timeout=10) as res:
            if res.status == 200:
                data = await res.json()
                return data[0]["token"] if isinstance(data, list) else data.get("token")
    except:
        return None

async def get_tokens_live():
    accounts = load_accounts()
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_token(session, uid, pwd) for uid, pwd in accounts.items()]
        results = await asyncio.gather(*tasks)
        return [token for token in results if token]

async def send_like_request(player_id, token):
    enc_id = encode_id(player_id)
    payload = f"08a7c4839f1e10{enc_id}1801"
    encrypted_payload = encrypt_data(payload)
    
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Unity-Version": "2018.4.11f1",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB49",
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(encrypted_payload)),
        "User-Agent": "Dalvik/2.1.0 (Linux; Android 9)",
        "Connection": "Keep-Alive",
        "Accept-Encoding": "gzip",
        "Cache-Control": "no-cache"
    }
    
    try:
        response = requests.post(
            "https://clientbp.ggblueshark.com/RequestAddingFriend",
            headers=headers,
            data=bytes.fromhex(encrypted_payload))
        
        print(response.text)
        return {"status": response.status_code, "message": response.text}
    except Exception as e:
        return {"status": 500, "message": str(e)}

@app.route('/SPM', methods=['GET'])
async def like_handler():
    uid = request.args.get("uid")
    if not uid:
        return jsonify({"error": "UID required"}), 400

    tokens = await get_tokens_live()
    if not tokens:
        return jsonify({"error": "No valid tokens"}), 401
    
    
    enc_id = encode_id(uid)
    payload = f"08a7c4839f1e10{enc_id}1801"
    enc_data = encrypt_data(payload)
    
    results = await asyncio.gather(*[send_like_request(uid, token) for token in tokens])
    success = sum(1 for r in results if r and r["status"] == 200)
    
    return jsonify({
        "successful_requests": success,
        "total_tokens": len(tokens),
        "debug": {"enc_data": enc_data}
    })

@app.route('/')
def home():
    return jsonify({"status": "active"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)