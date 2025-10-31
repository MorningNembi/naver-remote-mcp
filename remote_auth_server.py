import os
import re
import uuid
import httpx
from datetime import datetime
from fastmcp import FastMCP
from naver import NaverProvider # naver.py 커스터마이징

from dotenv import load_dotenv

load_dotenv()

NAVER_CLIENT_ID = os.getenv("NAVER_CLIENT_ID")
NAVER_CLIENT_SECRET = os.getenv("NAVER_CLIENT_SECRET")
BASE_URL = os.getenv("BASE_URL")

# 네이버 OAuth Provider 초기화
auth = NaverProvider(
    client_id=NAVER_CLIENT_ID,              
    client_secret=NAVER_CLIENT_SECRET,      
    base_url=BASE_URL,                    
    required_scopes=["openid"]         # 접근 권한 설정 필수 기본값 openid
)

mcp = FastMCP(name="Naver Remote MCP", auth=auth) # Naver OAuth 인증 적용

# 현재 시간 도구 정의
@mcp.tool(
    name="get_current_time",
    description="현재 시간을 반환하는 도구입니다. 한국 시간(KST, UTC+9) 기준으로 현재 날짜와 시간을 제공합니다."
)
# openAI API는 빈 properties를 허용하지 않으므로 더미 파라미터 설정
async def get_current_time(format: str = "default") -> dict:
    """현재 시간을 조회합니다.
    Args:
        format (str): 사용하지 않음 (호환성을 위한 더미 파라미터)
    
    Returns:
        {
            "datetime": str,  # ISO 8601 형식 (YYYY-MM-DDTHH:MM:SS)
            "date": str,  # 현재 날짜 (YYYY-MM-DD)
            "time": str,  # 현재 시간 (HH:MM:SS)
            "weekday": str,  # 요일 (한글)
            "timestamp": int  # Unix timestamp
        }
    """
    import pytz
    
    # 한국 시간대 설정
    kst = pytz.timezone('Asia/Seoul')
    now = datetime.now(kst)
    
    weekdays = ['월요일', '화요일', '수요일', '목요일', '금요일', '토요일', '일요일']
    
    return {
        "datetime": now.strftime("%Y-%m-%dT%H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "weekday": weekdays[now.weekday()],
        "timestamp": int(now.timestamp())
    }

# 네이버 검색 도구 정의
@mcp.tool(
    name="web_search",
    description="네이버 웹 검색을 수행하는 도구입니다."
)
async def web_search(query: str, display: int = 10, start: int = 1, sort: str = "sim") -> dict:
    """네이버 웹 검색을 수행합니다.
    Args:
        query (str): 검색어. 사용자의 요청을 반영한 구체적이고 문맥이 드러나는 검색 질의(ex. 2025년 개봉 예정인 SF 영화). 시점, 조건, 문맥 등을 포함할 것.
        display (int): 출력 건수 (1~100)
        start (int): 검색 시작 위치 (1~1000)
        sort (str): 정렬 옵션 ("sim" | "date")
    
    Returns:
        {
            "query": str,
            "total": int,
            "items": [{"title": str, "link": str, "description": str}]
        }
    """
    url = "https://openapi.naver.com/v1/search/webkr.json"
    params = {"query": query, "display": display, "start": start, "sort": sort}
    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
    }

    async with httpx.AsyncClient() as client:
        r = await client.get(url, headers=headers, params=params)
        r.raise_for_status()
        data = r.json()

    results = []
    for item in data.get("items", []):
        results.append({
            "title": re.sub(r"<.*?>", "", item.get("title") or "").strip(),
            "link": item.get("link"),
            "description": re.sub(r"<.*?>", "", item.get("description") or "").strip(),
        })

    return {
        "query": query,
        "total": data.get("total", 0),
        "items": results,
    }

# 네이버 캘린더 일정 추가 도구 정의
@mcp.tool(
    name="create_calendar_schedule",
    description="네이버 캘린더에 새로운 일정을 추가하는 도구입니다."
)
async def create_calendar_schedule(
    title: str,
    start_datetime: str,
    end_datetime: str,
    description: str = "",
    location: str = "",
) -> dict:
    """
    캘린더 일정 추가
    Args:
        title (str): 일정의 제목을 추가합니다.
        start_datetime (str): 일정이 시작하는 시간을 설정합니다.
        end_datetime (str): 일정이 끝나는 시간을 설정합니다.
        description (str): 일정에 대한 설명을 추가합니다.
        location (str): 일정의 장소를 추가합니다.

    Returns:
        {
            "success": bool,
            "message": str,
            "response": str  # (성공 시)
        }
        또는 실패 시
        {
            "success": bool,
            "error_code": int,  # (예외 발생 시 "error": str)
            "message": str
        }
    """
    from fastmcp.server.dependencies import get_access_token
    import urllib.request
    import urllib.parse
    from datetime import datetime as dt
    
    try:
        token = get_access_token()
        access_token = token.token
        
        header = "Bearer " + access_token
        url = "https://openapi.naver.com/calendar/createSchedule.json"
        
        # 날짜 형식 변환 네이버 캘린더가 지원하는 형식: "YYYYMMDDTHHMMSS"
        def parse_datetime(dt_str):
            # 이미 올바른 형식이면 그대로 반환
            if 'T' in dt_str and len(dt_str) == 15:
                return dt_str
            
            # "YYYY-MM-DD HH:MM:SS" 형식 변환
            try:
                parsed = dt.strptime(dt_str.replace('T', ' ').replace('-', '').replace(':', ''), '%Y%m%d %H%M%S')
                return parsed.strftime('%Y%m%dT%H%M%S')
            except:
                pass
            
            # "YYYY-MM-DD HH:MM:SS" 형식
            try:
                parsed = dt.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
                return parsed.strftime('%Y%m%dT%H%M%S')
            except:
                pass
            
            return dt_str
        
        start_datetime = parse_datetime(start_datetime)
        end_datetime = parse_datetime(end_datetime)
        
        # URL 인코딩
        cal_sum = urllib.parse.quote(title)
        cal_des = urllib.parse.quote(description) if description else ""
        cal_loc = urllib.parse.quote(location) if location else ""
        
        # 고유 ID 생성  
        uid = str(uuid.uuid4())[:14]
        
        # iCalendar 문자열 생성
        schedule_ical = "BEGIN:VCALENDAR\n"
        schedule_ical += "VERSION:2.0\n"
        schedule_ical += "PRODID:Naver Calendar\n"
        schedule_ical += "CALSCALE:GREGORIAN\n"
        schedule_ical += "BEGIN:VTIMEZONE\n"
        schedule_ical += "TZID:Asia/Seoul\n"
        schedule_ical += "BEGIN:STANDARD\n"
        schedule_ical += "DTSTART:19700101T000000\n"
        schedule_ical += "TZNAME:GMT%2B09:00\n"
        schedule_ical += "TZOFFSETFROM:%2B0900\n"
        schedule_ical += "TZOFFSETTO:%2B0900\n"
        schedule_ical += "END:STANDARD\n"
        schedule_ical += "END:VTIMEZONE\n"
        schedule_ical += "BEGIN:VEVENT\n"
        schedule_ical += "SEQUENCE:0\n"
        schedule_ical += "CLASS:PUBLIC\n"
        schedule_ical += "TRANSP:OPAQUE\n"
        schedule_ical += f"UID:{uid}\n"
        schedule_ical += f"DTSTART;TZID=Asia/Seoul:{start_datetime}\n"
        schedule_ical += f"DTEND;TZID=Asia/Seoul:{end_datetime}\n"
        schedule_ical += f"SUMMARY:{cal_sum} \n"
        
        if description:
            schedule_ical += f"DESCRIPTION:{cal_des} \n"
        if location:
            schedule_ical += f"LOCATION:{cal_loc} \n"
        
        now = datetime.now().strftime("%Y%m%dT%H%M%SZ")
        schedule_ical += f"CREATED:{now}\n"
        schedule_ical += f"LAST-MODIFIED:{now}\n"
        schedule_ical += f"DTSTAMP:{now}\n"
        schedule_ical += "END:VEVENT\n"
        schedule_ical += "END:VCALENDAR"
        
        data = "calendarId=defaultCalendarId&scheduleIcalString=" + schedule_ical
        request = urllib.request.Request(url, data=data.encode("utf-8"))
        request.add_header("Authorization", header)
        
        response = urllib.request.urlopen(request)
        rescode = response.getcode()
        
        if rescode == 200:
            response_body = response.read()
            result = response_body.decode('utf-8')
            return {
                "success": True,
                "message": "일정이 성공적으로 추가되었습니다.",
                "response": result
            }
        else:
            return {
                "success": False,
                "error_code": rescode,
                "message": f"일정 추가에 실패했습니다."
            }
            
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": "일정 추가 중 오류가 발생했습니다."
        }
    
if __name__ == "__main__":
    mcp.run(transport="streamable-http", path="/mcp")