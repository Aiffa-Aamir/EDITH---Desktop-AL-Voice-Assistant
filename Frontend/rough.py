import os
import json
import time
from dotenv import dotenv_values
import customtkinter as ctk
from tkinter import scrolledtext
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import scrolledtext

# Load .env variables
env_vars = dotenv_values(".env")
Assistantname = env_vars.get("ASSISTANTNAME", "Edith")

# Directory paths
current_dir = os.getcwd()
TempDirPath = os.path.join(current_dir, "Frontend", "Files")
GraphicsDirPath = os.path.join(current_dir, "Frontend", "Graphics")
ChatLogPath = os.path.join(current_dir, "Data", "Chatlog.json")

# Status caching
old_chat_message = ""
auto_scroll_enabled = True  # track whether user is at bottom of chat

def GraphicsDirectoryPath(filename):
    return os.path.join(GraphicsDirPath, filename)

def TempDirectoryPath(filename):
    return os.path.join(TempDirPath, filename)

def AnswerModifier(answer):
    lines = answer.split('\n')
    non_empty = [line.strip() for line in lines if line.strip()]
    return "\n".join(non_empty)

def QueryModifier(query):
    new_query = query.lower().strip()
    words = new_query.split()
    question_words = ["how","what","who","where","when","why","which","who's","whom","can you","what's","where's","how's"]
    
    if any(new_query.startswith(word) for word in question_words):
        if new_query[-1] not in ['?', '.', '!']:
            new_query += '?'
        elif new_query[-1] in ['.', '!']:
            new_query = new_query[:-1] + '?'
    else:
        if new_query[-1] not in ['?', '.', '!']:
            new_query += '.'
        elif new_query[-1] in ['?', '!']:
            new_query = new_query[:-1] + '.'
    return new_query.capitalize()
def SetMicrophoneStatus(command):
    with open(TempDirectoryPath("Mic.data"), "w", encoding="utf-8") as f:
        f.write(command)

def GetMicrophoneStatus():
    path = TempDirectoryPath("Mic.data")
    if not os.path.exists(path):
        return "False"
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()

def SetAssistantStatus(status):
    with open(TempDirectoryPath("Status.data"), "w", encoding="utf-8") as f:
        f.write(status)

def GetAssistantStatus():
    path = TempDirectoryPath("Status.data")
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()
    

def ShowTextToScreen(text):
    with open(TempDirectoryPath("Responses.data"), "w", encoding="utf-8") as f:
        f.write(text)

class MicToggleButton(ctk.CTkButton):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        
        # Load both icons
        self.mic_on_icon =  ctk.CTkImage(light_image=Image.open("Mic_on.png"), dark_image=Image.open("Mic_on.png"), size=(60,60))

        self.mic_off_icon = ctk.CTkImage(light_image=Image.open("Mic_off.png"), dark_image=Image.open("Mic_off.png"), size=(60,60))
        
        # Initial state
        self.toggled = False
        self.configure(image=self.mic_off_icon, text="", fg_color="transparent", hover_color="#222", command=self.toggle)
        
    def toggle(self):
        self.toggled = not self.toggled
        if self.toggled:
            self.configure(image=self.mic_on_icon)
            SetMicrophoneStatus("False")   # same logic as MicButtonInitialed
        else:
            self.configure(image=self.mic_off_icon)
            SetMicrophoneStatus("True")    # same logic as MicButtonClosed


class StatusUpdater:
    def __init__(self, label_widget):
        self.label_widget = label_widget
        self.update_status()

    def update_status(self):
        status = GetAssistantStatus()
        self.label_widget.configure(text=status)
        self.label_widget.after(500, self.update_status)

class AnimatedGIF(ctk.CTkLabel):
    def __init__(self, master, gif_path, delay=50, **kwargs):
        super().__init__(master, **kwargs)
        self.gif_path = gif_path
        self.delay = delay
        self.frames = []
        self.load_frames()
        self.current_frame = 0
        self.animate()

    def load_frames(self):
        gif = Image.open(self.gif_path)
        try:
            while True:
                frame = gif.copy()
                frame = frame.convert("RGBA")
                self.frames.append(ImageTk.PhotoImage(frame))
                gif.seek(len(self.frames))  # move to next frame
        except EOFError:
            pass  # end of gif

    def animate(self):
        if self.frames:
            self.configure(image=self.frames[self.current_frame])
            self.current_frame = (self.current_frame + 1) % len(self.frames)
            self.after(self.delay, self.animate)


class HomeTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="black", **kwargs)
        
        # 🌀 Jarvis GIF Animation
        self.gif_widget = AnimatedGIF(
            self,
            gif_path=GraphicsDirectoryPath("Jarvis.gif"),
            delay=50
        )
        self.gif_widget.pack(pady=(0, 20), expand=True)

        # 📝 Assistant Status Label
        self.status_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=16),
            text_color="white"
        )
        self.status_label.pack(pady=(0, 15))

        # 🎤 Mic Toggle Button
        self.mic_button = MicToggleButton(self)
        self.mic_button.pack(pady=(0, 50))

        # Start periodic status updates
        self.status_updater = StatusUpdater(self.status_label)




class ChatTab(ctk.CTkFrame):
    def __init__(self, master, chatlog_path="Data/Chatlog.json", **kwargs):
        super().__init__(master, fg_color="black", **kwargs)
        self.chatlog_path = chatlog_path
        self.last_messages = ""
        self.auto_scroll_enabled = True  # controls snap behavior

        # 🧭 Scrollable Chat Box
        self.chat_box = scrolledtext.ScrolledText(
            self,
            wrap="word",
            font=("Arial", 14),
            bg="#1e1e1e",
            fg="white",
            insertbackground="white",
            borderwidth=0,
            highlightthickness=0
        )
        self.chat_box.pack(expand=True, fill="both", padx=10, pady=10)
        self.chat_box.configure(state="disabled")

        # 🖱 Detect Manual Scroll
        self.chat_box.bind("<Button-1>", self._on_user_scroll)
        self.chat_box.bind("<MouseWheel>", self._on_user_scroll)
        self.chat_box.bind("<ButtonRelease-1>", self._on_scroll_release)

        # Start periodic refresh
        self.after(500, self.refresh_chat)

    def _on_user_scroll(self, event=None):
        """User started scrolling → temporarily disable auto-scroll."""
        self.auto_scroll_enabled = False

    def _on_scroll_release(self, event=None):
        """Re-enable auto-scroll if scrollbar is back at bottom."""
        self.after(300, self._check_scroll_position)

    def _check_scroll_position(self):
        """Only re-enable auto-scroll when user is at the bottom."""
        if self.chat_box.yview()[1] == 1.0:
            self.auto_scroll_enabled = True

    def refresh_chat(self):
        """Reload chat messages from JSON and update display."""
        try:
            with open(self.chatlog_path, "r", encoding="utf-8") as f:
                messages = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            messages = []

        formatted = self._format_messages(messages)

        if formatted != self.last_messages:
            self.chat_box.configure(state="normal")
            self.chat_box.delete("1.0", "end")
            self.chat_box.insert("end", formatted)
            self.chat_box.configure(state="disabled")

            if self.auto_scroll_enabled:
                self.chat_box.yview_moveto(1.0)  # scroll to bottom

            self.last_messages = formatted

        self.after(500, self.refresh_chat)

    def _format_messages(self, messages):
        """Reverse like WhatsApp and format nicely."""
        lines = []
        for m in messages:
            role = m.get("role", "")
            content = m.get("content", "")
            if role == "user":
                lines.append(f"🧍 {content}")
            elif role == "assistant":
                lines.append(f"🤖 {content}")
            else:
                lines.append(content)
        return "\n\n".join(lines)

# import customtkinter as ctk
# from HomeTab import HomeTab   # your converted Home tab class
# from ChatTab import ChatTab   # the one we just wrote

# 🌙 Optional — Dark theme setup
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class MainApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # 🪟 Window Settings
        self.title("My AI Assistant")
        self.geometry("1100x700")
        self.minsize(800, 500)

        # 📌 Main Layout
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # 🧭 Tab View
        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=0, column=0, sticky="nsew")

        # 🏡 Home Tab
        self.tabview.add("Home")
        self.home_tab = HomeTab(self.tabview.tab("Home"))
        self.home_tab.grid(row=0, column=0, sticky="nsew")

        # 💬 Chat Tab
        self.tabview.add("Chat")
        self.chat_tab = ChatTab(self.tabview.tab("Chat"))
        self.chat_tab.grid(row=0, column=0, sticky="nsew")


if __name__ == "__main__":
    app = MainApp()
    app.mainloop()
