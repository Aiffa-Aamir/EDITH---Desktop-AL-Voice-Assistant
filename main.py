from Frontend.GUI import (
    GraphicsUserInterface,
    SetAssistantStatus,
    ShowTextToSpeech,   # fixed name
    TempDirectoryPath,
    SetMicrophoneStatus,
    AnswerModifier,
    QueryModifier,
    GetMicrophoneStatus,
    GetAssistantStatus
)
from Backend.Model import FirstLayerDMM
from Backend.RealtimeSearchEngine import RealtimeSearchEngine
from Backend.Automation import Automation
from Backend.SpeechToText import SpeechRecognition
from Backend.Chatbot import Chatbot
from Backend.TextToSpeech import TextToSpeech
from dotenv import dotenv_values
from asyncio import run
from time import sleep
import subprocess
import threading
import json
import os

env_ars = dotenv_values(".env")
Username = env_ars.get("Username")
Assistantname = env_ars.get("Assistantname")
DefaultMessage = f"[{Username}] Hello {Assistantname}, How are you?\n[{Assistantname}] Welcome {Username}. I am doing well. How may I help you?"
subprocesses = []
Functions = ["open", "close", "play", "system", "content", "google search", "youtube search"]


def ShowDefaultChatInfoChats():
    with open("DataChatLog.json", "r", encoding='utf-8') as file:
        if len(file.read()) == 0:
            with open(TempDirectoryPath('Database.data'), 'w', encoding='utf-8') as db_file:
                db_file.write("")
            with open(TempDirectoryPath('Response.data'), 'w', encoding='utf-8') as resp_file:
                resp_file.write(DefaultMessage)


def ReadChatLogJson():
    with open("DataChatLog.json", 'r', encoding='utf-8') as file:
        chatLog_data = json.load(file)
        return chatLog_data


def ChatLogIntegration():
    json_data = ReadChatLogJson()
    formatted_chatLog = ""
    for entry in json_data:
        if entry['role'] == "user":
            formatted_chatLog += f"[User: {entry['content']}]\n"
        elif entry['role'] == "assistant":
            formatted_chatLog += f"[Assistant: {entry['content']}]\n"
    
    formatted_chatLog = formatted_chatLog.replace("User", Username + " ")
    formatted_chatLog = formatted_chatLog.replace("Assistant", Assistantname + " ")
    
    with open(TempDirectoryPath('Database.data'), 'w', encoding='utf-8') as file:
        file.write(QueryModifier(formatted_chatLog))


def ShowChatsOnGUI():
    with open(TempDirectoryPath('Database.data'), "r", encoding='utf-8') as file:
        data = file.read()
        if len(str(data)) > 0:
            lines = data.split('\n')
            result = '\n'.join(lines)
            with open(TempDirectoryPath('Responses.data'), 'w', encoding='utf-8') as resp_file:
                resp_file.write(result)


def InitialExecution():
    SetMicrophoneStatus("False")
    ShowTextToSpeech("")   # fixed
    ShowDefaultChatInfoChats()
    ChatLogIntegration()
    ShowChatsOnGUI()


def MainExecution():
    TaskExecution = False
    ImageExecution = False
    ImageGenerationQuery = ""
    SetAssistantStatus("Listening ...")
    Query = SpeechRecognition()
    ShowTextToSpeech(f"{Username} : {Query}")   # fixed
    SetAssistantStatus("Thinking ...")
    Decision = FirstLayerDMM(Query)

    print("")
    print(f"Decision : {Decision}")
    print("")
    
    general_flag = any([1 for i in Decision if i.startswith("general")])
    realtime_flag = any([1 for i in Decision if i.startswith("realtime")])

    Message_query = ' and '.join(
        [' '.join(i.split()[1:]) for i in Decision if i.startswith("general") or i.startswith("realtime")]
    )

    for queries in Decision:
        if "generate" in queries:
            ImageGenerationQuery = str(queries)
            ImageExecution = True

    for queries in Decision:
        if TaskExecution == False:
            if any(queries.startswith(func) for func in Functions):
                run(Automation(list(Decision)))
                TaskExecution = True

    if ImageExecution == True:
        with open(r"Frontend/Files/ImageGeneration.data", "w") as file:
            file.write(f"{ImageGenerationQuery},True")

        try:
            p1 = subprocess.Popen(['python', r'Backend/ImageGeneration.py'],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                stdin=subprocess.PIPE, shell=False)
            subprocesses.append(p1)
        except Exception as e:
            print(f"Error starting ImageGeneration.py: {e}")

    if general_flag and realtime_flag or realtime_flag:
        SetAssistantStatus("Searching ...")
        Answer = RealtimeSearchEngine(QueryModifier(Message_query))
        ShowTextToSpeech(f"{Assistantname} : {Answer}")   # fixed
        SetAssistantStatus("Answering ...")
        TextToSpeech(Answer)
        return True
    else:
        for Queries in Decision:
            if general_flag and realtime_flag or realtime_flag:
                SetAssistantStatus("Searching ...")
                Answer = RealtimeSearchEngine(QueryModifier(Message_query))
                ModifiedAnswer = AnswerModifier(Answer)   # NEW
                ShowTextToSpeech(f"{Assistantname} : {ModifiedAnswer}")
                SetAssistantStatus("Answering ...")
                TextToSpeech(ModifiedAnswer)
                return True
            elif "general" in Queries:
                SetAssistantStatus("Thinking ...")
                QueryFinal = Queries.replace("general", "")
                Answer = Chatbot(QueryModifier(QueryFinal))
                ModifiedAnswer = AnswerModifier(Answer)   # NEW
                ShowTextToSpeech(f"{Assistantname} : {ModifiedAnswer}")
                SetAssistantStatus("Answering ...")
                TextToSpeech(ModifiedAnswer)
                return True

            elif "realtime" in Queries:
                SetAssistantStatus("Searching ...")
                QueryFinal = Queries.replace("realtime ", "")
                Answer = RealtimeSearchEngine(QueryModifier(QueryFinal))
                ModifiedAnswer = AnswerModifier(Answer)   # NEW
                ShowTextToSpeech(f"{Assistantname} : {ModifiedAnswer}")
                SetAssistantStatus("Answering ...")
                TextToSpeech(ModifiedAnswer)
                return True

            elif "exit" in Queries:
                QueryFinal = 'Okay, Bye!'
                Answer = Chatbot(QueryModifier(QueryFinal))
                ModifiedAnswer = AnswerModifier(Answer)   # NEW
                ShowTextToSpeech(f"{Assistantname} : {ModifiedAnswer}")
                SetAssistantStatus("Answering ...")
                TextToSpeech(ModifiedAnswer)
                SetAssistantStatus("Answering ...")
                os._exit(1)



def FirstThread():
    while True:
        CurrentStatus = GetMicrophoneStatus()
        if CurrentStatus == 'True':
            MainExecution()
        else:
            AISStatus = GetAssistantStatus()
            if "Available..." in AISStatus:
                sleep(0.1)
            else:
                SetAssistantStatus("Available...")


def SecondThread():
    GraphicsUserInterface()


if __name__ == "__main__":
    thread1 = threading.Thread(target=FirstThread, daemon=True)
    thread1.start()
    SecondThread()
