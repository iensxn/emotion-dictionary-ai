import os
import sqlite3
from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from dotenv import load_dotenv
import google.generativeai as genai
import json
import random # 導入 random 模組

# 載入環境變數
load_dotenv()

app = Flask(__name__)
app.secret_key = 'your_secret_key_here' # 請務必更改為一個複雜且安全的密鑰

# 配置 Gemini API 金鑰
GEMINI_API_KEY = os.getenv("Gemini_API")
if not GEMINI_API_KEY:
    raise ValueError("未找到 Gemini_API，請檢查 .env 檔案。")
genai.configure(api_key=GEMINI_API_KEY)

# 初始化資料庫
DATABASE = 'emotiondictionaryDATABASE'
USERS_DATABASE = 'usersDATABASE'

def init_db():
    # 情緒字典資料庫
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    # 修改：將表格名稱保留為 'emotions' (為了向後兼容和語義)，但欄位結構大改
    # emotions 表：用於儲存每個獨立的「詞彙」及其對應的「主要情緒判斷」
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS emotions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sub_word TEXT NOT NULL UNIQUE,  -- 詞彙本身 (例如：高興、興奮、難過)
            main_emotion TEXT             -- 這個詞彙被分類到的情緒 (例如：快樂、悲傷)，可以為 NULL
        )
    ''')
    # 修改：調整初始數據以符合 'sub_word', 'main_emotion' 結構
    # 這裡我們插入詞彙，並將 main_emotion 先設為 NULL 或預設值
    # 這些是我們希望用戶來判斷其主要情緒的詞彙
    initial_words_to_judge = [
        ('高興', '快樂'), # 這些是已知判斷的
        ('興奮', '快樂'),
        ('愉悅', '快樂'),
        ('開心', '快樂'),
        ('歡喜', '快樂'),
        ('難過', '悲傷'),
        ('憂愁', '悲傷'),
        ('沮喪', '悲傷'),
        ('低落', '悲傷'),
        ('哀傷', '悲傷'),
        ('安詳', '平靜'),
        ('寧靜', '平靜'),
        ('從容', '平靜'),
        ('心安', '平靜'),
        ('淡定', '平靜'),
        ('生氣', '憤怒'),
        ('不滿', '憤怒'),
        ('惱怒', '憤怒'),
        ('怒火', '憤怒'),
        ('狂怒', '憤怒'),
        ('驚喜', '驚訝'),
        ('意外', '驚訝'),
        ('震驚', '驚訝'),
        ('詫異', '驚訝'),
        ('瞠目結舌', '驚訝'),
        ('害怕', '恐懼'),
        ('恐慌', '恐懼'),
        ('膽怯', '恐懼'),
        ('心驚膽戰', '恐懼'),
        ('毛骨悚然', '恐懼'),
        ('靜謐', None), # 這些是等待用戶判斷的詞彙，初始化為 NULL
        ('繁星', None),
        ('晨曦', None),
        ('微醺', None),
        ('絢爛', None),
        ('斑駁', None),
        ('空靈', None),
        ('馥郁', None),
        ('闌珊', None),
        ('漣漪', None),
        ('熱愛', None),
        ('喜愛', None),
        ('愛慕', None),
        ('鍾情', None),
        ('深愛', None),
        ('迷戀', None),
        ('眷戀', None),
        ('摯愛', None),
        ('親情', None),
        ('友情', None),
        ('熱情', None),
        ('狂熱', None),
        ('熱戀', None),
        ('渴望', None),
        ('奔放', None),
        ('溫柔', None),
        ('溫暖', None),
        ('慈愛', None),
        ('關懷', None),
        ('體貼', None),
        ('依賴', None),
        ('懷念', None),
        ('留戀', None),
        ('牽掛', None),
        ('尊重', None), # 為了讓AI有更多可判斷的詞彙
        ('崇拜', None),
        ('感激', None)
    ]
    for sub_word, main_emotion in initial_words_to_judge:
        try:
            cursor.execute("INSERT INTO emotions (sub_word, main_emotion) VALUES (?, ?)", (sub_word, main_emotion))
        except sqlite3.IntegrityError:
            pass # 如果 sub_word 已存在則跳過
    conn.commit()
    conn.close()

    # 使用者資料庫 (保持不變)
    conn_users = sqlite3.connect(USERS_DATABASE)
    cursor_users = conn_users.cursor()
    cursor_users.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    ''')
    try:
        cursor_users.execute("INSERT INTO users (username, password) VALUES (?, ?)", ('username', 'password'))
    except sqlite3.IntegrityError:
        pass
    conn_users.commit()
    conn_users.close()


# 確保資料庫在應用程式啟動時初始化
with app.app_context():
    init_db()

# --- 登入/註冊相關路由 (保持不變) ---
@app.route('/')
def home():
    if 'username' in session:
        return redirect(url_for('dictionary'))
    return redirect(url_for('login_page'))

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/register')
def register_page():
    return render_template('register.html')

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    username = data.get('username')
    password = data.get('password')

    conn = sqlite3.connect(USERS_DATABASE)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
    user = cursor.fetchone()
    conn.close()

    if user:
        session['username'] = username
        return jsonify({"message": "登入成功"}), 200
    else:
        return jsonify({"error": "使用者名稱或密碼錯誤"}), 401

@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.json
    username = data.get('username')
    password = data.get('password')

    conn = sqlite3.connect(USERS_DATABASE)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        conn.commit()

        session['username'] = username

        return jsonify({"message": "註冊成功，已自動登入"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "使用者名稱已存在"}), 409
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        conn.close()

@app.route('/api/logout')
def api_logout():
    session.pop('username', None)
    return jsonify({"message": "登出成功"}), 200

# --- 情緒字典主頁及 API ---
@app.route('/dictionary')
def dictionary():
    if 'username' not in session:
        return redirect(url_for('login_page'))
    return render_template('index.html')


@app.route('/search_emotion', methods=['POST'])
def search_emotion():
    if 'username' not in session:
        return jsonify({"error": "未經授權，請先登入"}), 401

    data = request.json
    emotion_input = data.get('emotionInput', '').strip()
    force_gemini = data.get('force_gemini', False) # 是否強制呼叫 Gemini

    # 輔助函數：從資料庫查詢情緒詞彙
    # 修改：從 emotions 表查詢 sub_word 和 main_emotion
    def query_db_for_emotion_words(input_text):
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        # 查詢 sub_word 或 main_emotion
        query = "SELECT sub_word, main_emotion FROM emotions WHERE sub_word LIKE ? OR main_emotion LIKE ?"
        params = (f'%{input_text}%', f'%{input_text}%')
        cursor.execute(query, params)
        db_results = cursor.fetchall()
        conn.close()
        # 將結果格式化為前端所需的字典列表
        return [{"sub_word": r[0], "main_emotion": r[1] if r[1] else "未分類"} for r in db_results] # 如果 main_emotion 是 NULL 則顯示「未分類」

    # 如果沒有輸入情緒詞彙，且沒有強制呼叫 Gemini，則返回所有詞彙
    if not emotion_input and not force_gemini:
        return jsonify(query_db_for_emotion_words("")) # 傳空字串表示查詢所有

    # 先嘗試從資料庫查詢
    db_found_results = query_db_for_emotion_words(emotion_input)

    # 如果強制呼叫 Gemini，或者資料庫中沒有找到結果 (且有輸入情緒詞彙)
    if force_gemini or (emotion_input and not db_found_results):
        try:
            model = genai.GenerativeModel('gemini-1.5-flash-latest')

            # 修改 Gemini Prompt：要求返回主情緒和多個子詞彙，JSON 格式保持一致
            # 這裡的目的是讓 Gemini 判斷輸入詞彙的主要情緒，並可能返回多個相關詞彙
            prompt = f"請針對詞彙 '{emotion_input}'，判斷其可能屬於的主情緒類別，並列出數個與該詞彙相關的具體詞彙。請以 JSON 格式回覆，例如：[{{\"sub_word\": \"高興\", \"main_emotion\": \"快樂\"}}, {{\"sub_word\": \"興奮\", \"main_emotion\": \"快樂\"}}]。如果沒有找到相關詞彙或無法判斷，請回覆 []。"


            print(f"Calling Gemini with prompt: {prompt}")
            response = model.generate_content(prompt)
            print(f"Gemini raw response: {response.text}")

            gemini_response_text = response.text.strip()

            # 移除開頭的 ```json 和結尾的 ```
            if gemini_response_text.startswith('```json'):
                gemini_response_text = gemini_response_text[len('```json'):]
            if gemini_response_text.endswith('```'):
                gemini_response_text = gemini_response_text[:-len('```')]
            gemini_response_text = gemini_response_text.strip()

            try:
                gemini_data = json.loads(gemini_response_text)
                final_results = []
                if isinstance(gemini_data, list):
                    conn = sqlite3.connect(DATABASE)
                    cursor = conn.cursor()
                    for item in gemini_data:
                        sub_word = item.get('sub_word')
                        main_emotion = item.get('main_emotion')

                        if sub_word:
                            try:
                                # 嘗試插入，如果 sub_word 已經存在，則更新其 main_emotion
                                cursor.execute("INSERT INTO emotions (sub_word, main_emotion) VALUES (?, ?)",
                                               (sub_word, main_emotion))
                                final_results.append({"sub_word": sub_word, "main_emotion": main_emotion})
                            except sqlite3.IntegrityError:
                                # 如果 sub_word 已存在，則更新 main_emotion
                                cursor.execute("UPDATE emotions SET main_emotion = ? WHERE sub_word = ?",
                                               (main_emotion, sub_word))
                                final_results.append({"sub_word": sub_word, "main_emotion": main_emotion}) # 加入到返回結果
                            except Exception as e:
                                print(f"處理詞彙 '{sub_word}' 時發生錯誤: {e}")
                    conn.commit()
                    conn.close()
                    # 返回 Gemini 生成或更新的結果，去重處理
                    seen = set()
                    unique_final_results = []
                    for d in final_results:
                        t = tuple(sorted(d.items()))
                        if t not in seen:
                            seen.add(t)
                            unique_final_results.append(d)
                    return jsonify(unique_final_results)
                else:
                    return jsonify([]), 200
            except json.JSONDecodeError:
                print(f"Gemini response is not valid JSON (after cleaning): {gemini_response_text}")
                return jsonify([]), 200

        except Exception as e:
            print(f"呼叫 Gemini API 發生錯誤: {e}")
            return jsonify({"error": f"無法從 Gemini 獲取情緒詞彙: {e}"}), 500
    else:
        # 如果資料庫中找到結果，直接返回資料庫結果
        return jsonify(db_found_results)

# --- 新增情緒判斷頁面相關路由 ---
@app.route('/quiz')
def quiz_page():
    if 'username' not in session:
        return redirect(url_for('login_page'))
    return render_template('quiz.html')

@app.route('/get_random_word', methods=['GET'])
def get_random_word():
    if 'username' not in session:
        return jsonify({"error": "未經授權，請先登入"}), 401
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # 隨機選擇一個 main_emotion 為 NULL 或空 的 sub_word
    cursor.execute("SELECT sub_word FROM emotions WHERE main_emotion IS NULL OR main_emotion = '' ORDER BY RANDOM() LIMIT 1")
    word = cursor.fetchone()
    conn.close()
    
    if word:
        return jsonify({"sub_word": word[0]})
    else:
        return jsonify({"message": "所有詞彙都已被判斷或資料庫中沒有詞彙。"}), 200

@app.route('/submit_judgment', methods=['POST'])
def submit_judgment():
    if 'username' not in session:
        return jsonify({"error": "未經授權，請先登入"}), 401
    
    data = request.json
    sub_word = data.get('sub_word')
    main_emotion = data.get('main_emotion')
    
    if not sub_word or not main_emotion:
        return jsonify({"error": "詞彙和情緒都不能為空"}), 400
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    try:
        # 更新 existing sub_word 的 main_emotion
        cursor.execute("UPDATE emotions SET main_emotion = ? WHERE sub_word = ?", (main_emotion, sub_word))
        conn.commit()
        if cursor.rowcount == 0:
            # 如果沒有更新任何行，可能是該詞彙不存在，則嘗試插入
            cursor.execute("INSERT INTO emotions (sub_word, main_emotion) VALUES (?, ?)", (sub_word, main_emotion))
            conn.commit()
        return jsonify({"message": f"'{sub_word}' 的情緒已更新為 '{main_emotion}'"}), 200
    except Exception as e:
        conn.rollback()
        print(f"提交判斷時發生錯誤: {e}")
        return jsonify({"error": f"提交判斷失敗: {e}"}), 500
    finally:
        conn.close()


if __name__ == '__main__':
    app.run(debug=True)