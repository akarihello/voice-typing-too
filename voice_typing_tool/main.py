import pyttsx3
from pynput import keyboard
import threading
import time
import queue
from romanji_rules import ROMANJI_RULES

# --- 1. ローマ字変換ロジック ---
# (RomanjiConverter クラスは変更なし)
class RomanjiConverter:
    def __init__(self):
        self.buffer = ""
        self.rules = ROMANJI_RULES

    def process_key(self, key_char):
        key_char = key_char.lower()
        output_hiragana = []
        temp_buffer = self.buffer + key_char

        # (ロジックは省略 - 変更なし)
        if len(temp_buffer) == 1:
            if temp_buffer in self.rules:
                output_hiragana.append(self.rules[temp_buffer])
                self.buffer = ""
            else:
                self.buffer = temp_buffer
        
        elif len(temp_buffer) == 2:
            
            # 2文字で変換ルールに一致した場合 (例: ka, nn)
            if temp_buffer in self.rules:
                output_hiragana.append(self.rules[temp_buffer])
                self.buffer = ""
            
            # 🚀 促音のチェック: 同じ子音の連続 (例: kk, tt)
            elif self.buffer == key_char and self.buffer not in "aieuon":
                # 母音、'n'以外の文字が連続した場合
                output_hiragana.append("っ") 
                self.buffer = key_char # 2文字目 (子音) を新しいバッファとして残す
            
            # nの後の処理 (既存のロジック)
            elif self.buffer == "n" and key_char not in "aieuo":
                output_hiragana.append("ん")
                self.buffer = key_char
            
            # 母音連続の処理 (既存のロジック)
            elif self.buffer in "aieuo" and key_char in "aieuo":
                output_hiragana.append(self.rules[self.buffer])
                self.buffer = key_char

            else:
                # 2文字で変換しない場合、現在の文字をバッファにする (例: kb -> b)
                self.buffer = key_char

        elif len(temp_buffer) == 3:
            if temp_buffer in self.rules:
                # 3文字で拗音に一致した場合 (例: sho -> しょ)
                output_hiragana.append(self.rules[temp_buffer])
                self.buffer = ""
            else:
                # 3文字で変換ルールに一致しなかった場合
                # 最初の2文字(self.buffer)を確定させ、現在の文字を新しいバッファにする
                # ただし、ロジックをシンプルにするため、ここではバッファをリセット
                self.buffer = key_char
        
        else:
            # 4文字以上になったらバッファをリセット
            self.buffer = ""

        return "".join(output_hiragana)


# --- 2. 読み上げ機能 (TTS) と専用スレッド ---

tts_queue = queue.Queue()
running = True # グローバルな実行フラグ

# TTS処理を専門に行うワーカークラス
class TTS_Worker(threading.Thread):
    def __init__(self):
        super().__init__()
        self.engine = pyttsx3.init()
        # 日本語ボイスの設定 (安定のため、ワーカー内で初期化)
        voices = self.engine.getProperty('voices')
        for voice in voices:
            if 'japanese' in voice.name.lower():
                self.engine.setProperty('voice', voice.id)
                break

    def run(self):
        global running
        while running:
            try:
                # キューから読み上げテキストを取得 (タイムアウトを設定)
                text_to_speak = tts_queue.get(timeout=0.05) 
                
                print(f"-> 読み上げ開始: {text_to_speak}")
                self.engine.say(text_to_speak)
                self.engine.runAndWait() # 完了を待つ
                
            except queue.Empty:
                # キューが空の場合はスリープせずにループを続行（CPU負荷軽減のため）
                # タイムアウトが短いので、ほとんどすぐに次のチェックに移る
                pass
            except Exception as e:
                # 読み上げ中にエラーが発生した場合
                print(f"TTSワーカーエラー: {e}")
                running = False
                break
        
        # 終了時にエンジンを停止
        self.engine.stop()
        print("TTSワーカー終了。")


def speak_text(text):
    """テキストをキューに追加する関数。"""
    print(f"-> 読み上げ要求をキューに追加: {text}")
    tts_queue.put(text)
    

# --- 3. キーボード入力の監視 ---

converter = RomanjiConverter()

def on_press(key):
    global running
    try:
        if key == keyboard.Key.esc:
            running = False
            return False 
        
        if hasattr(key, 'char') and 'a' <= key.char.lower() <= 'z':
            
            previous_buffer = converter.buffer
            hiragana = converter.process_key(key.char)
            
            display_char = key.char.lower()
            
            if hiragana:
                print(f"入力: {display_char} | 待機: '{previous_buffer}' | 読み上げ: **{hiragana}** | バッファ: '{converter.buffer}'")
            else:
                print(f"入力: {display_char} | 待機: '{previous_buffer}' | 読み上げ: **(なし)** | バッファ: '{converter.buffer}'")

            if hiragana:
                speak_text(hiragana)
                
    except Exception as e:
        print(f"キー入力処理エラー: {e}")
        running = False
        return False

# --- メイン実行部分 ---
if __name__ == "__main__":
    print("--- ローマ字即時読み上げツールを開始しました ---")
    print("アルファベットを入力してください (Escキーで終了)")

    # 1. TTSワーカー (読み上げ専用スレッド) を起動
    tts_worker = TTS_Worker()
    tts_worker.start()

    # 2. キーボードリスナーを起動
    listener = keyboard.Listener(on_press=on_press)
    listener.start()

    # 3. メインスレッドは、終了フラグが立つまで待機
    while running:
        time.sleep(0.1)

    # 4. クリーンアップ
    listener.stop()
    listener.join() 
    
    tts_worker.join() # TTSワーカーが完全に終了するのを待つ

    print("--- ツールを終了しました ---")