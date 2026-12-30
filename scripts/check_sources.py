import json, urllib.request, datetime
from pathlib import Path
SOURCES = {
 "JEE Main":"https://jeemain.nta.nic.in/",
 "JEE Advanced":"https://jeeadv.ac.in/",
 "IAT":"https://iiseradmission.in/",
 "NEST":"https://www.nestexam.in/",
 "BITSAT":"https://www.bitsadmission.com/",
 "CUET-UG":"https://cuet.nta.nic.in/",
 "VITEEE":"https://viteee.vit.ac.in/",
 "MAHE":"https://www.manipal.edu/",
 "COMEDK":"https://www.comedk.org/",
 "IIIT Hyderabad UGEE":"https://ugadmissions.iiit.ac.in/"
}
results=[]
for name,url in SOURCES.items():
    req=urllib.request.Request(url,headers={"User-Agent":"ExamRadar2027-source-monitor/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=25) as response:
            results.append({"exam":name,"url":url,"status":response.status,"reachable":200 <= response.status < 400})
    except Exception as exc:
        results.append({"exam":name,"url":url,"reachable":False,"note":type(exc).__name__})
ok=sum(1 for x in results if x["reachable"])
now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
Path("monitor.json").write_text(json.dumps({"checked_at":now,"summary":f"{ok}/{len(results)} official portals reachable. Reachability is not date verification.","sources":results},indent=2)+"\n",encoding="utf-8")
