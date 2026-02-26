import os
import time
import requests
import schedule
from dotenv import load_dotenv
from ddgs import DDGS
from google import genai

# 加载环境变量
load_dotenv()

DINGTALK_WEBHOOK_URL = os.getenv("DINGTALK_WEBHOOK_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SCHEDULE_TIME = os.getenv("SCHEDULE_TIME", "08:00")
SEARCH_QUERY = os.getenv("SEARCH_QUERY", "短剧 AIGC")

def get_news(query):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 正在搜索关键词: {query}")
    try:
        # 搜索过去一天的相关新闻
        results = list(DDGS().text(f"{query} news", safesearch='Off', timelimit='d', max_results=15))
        if not results:
            return "今天没有找到相关新闻。"
        
        context = ""
        for i, res in enumerate(results):
            context += f"{i+1}. 标题: {res.get('title')}\n   摘要: {res.get('body')}\n   链接: {res.get('href')}\n\n"
        return context
    except Exception as e:
        print(f"获取新闻失败: {e}")
        return f"获取新闻失败: {e}"

def generate_summary(news_context):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 正在生成 AI 早报总结...")
    if not GEMINI_API_KEY:
        print("未配置 GEMINI_API_KEY，返回原始新闻数据。")
        return f"### AI 早报：{SEARCH_QUERY}\n\n由于未配置API Key，以下为今日原始搜索资讯：\n\n{news_context}"

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        prompt = f"""
        你是我的专属早报助理。请根据以下我为你搜集到的关于“{SEARCH_QUERY}”的最新资讯，帮我总结一份结构清晰、重点突出的早报。
        
        早报格式要求：
        1. 核心观点（一两句话概括今天的重要趋势或重大新闻）
        2. 关键资讯简报（提取3-5条最重要的新闻，以列表形式展示，包含标题和一句话摘要，并附上Markdown格式的原链接）
        3. 语气要专业、清晰，适合在钉钉群内阅读。
        
        如果搜集到的内容没有实质性信息，请礼貌地说明今天没有找到特别重要的新资讯。
        
        今日搜索资讯：
        {news_context}
        """
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )
        return response.text
    except Exception as e:
        print(f"生成总结失败: {e}")
        return f"生成总结时出错: {e}\n\n原始搜索数据:\n{news_context}"

def send_dingtalk_message(content):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 正在发送早报至钉钉...")
    if not DINGTALK_WEBHOOK_URL:
        print("未配置 DINGTALK_WEBHOOK_URL，跳过发送步骤。")
        return

    headers = {'Content-Type': 'application/json;charset=utf-8'}
    data = {
        "msgtype": "markdown",
        "markdown": {
            # 标题必须包含钉钉机器人安全设置中的“自定义关键词”，如“早报”
            "title": f"{SEARCH_QUERY} 每日早报",
            "text": f"### {SEARCH_QUERY} 每日早报\n\n{content}"
        }
    }
    try:
        response = requests.post(DINGTALK_WEBHOOK_URL, headers=headers, json=data)
        if response.status_code == 200:
            print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 钉钉消息发送成功。")
        else:
            print(f"钉钉消息发送失败: {response.text}")
    except Exception as e:
        print(f"发送钉钉消息异常: {e}")

def job():
    print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] --- 开始执行每日早报任务 ---")
    news_context = get_news(SEARCH_QUERY)
    summary = generate_summary(news_context)
    send_dingtalk_message(summary)
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] --- 任务执行完成 ---\n")

def main():
    print(f"初始化早报服务成功！当前配置每天执行时间为 {SCHEDULE_TIME}。")
    print("程序将保持运行状态以等待定时任务触发。按 Ctrl+C 可退出。")
    
    # 设置定时任务
    schedule.every().day.at(SCHEDULE_TIME).do(job)

    # 进入挂起循环
    while True:
        schedule.run_pending()
        time.sleep(10)

if __name__ == "__main__":
    main()