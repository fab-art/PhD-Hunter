import asyncio, os, re
from urllib.parse import quote_plus, urljoin
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx
from bs4 import BeautifulSoup
app=FastAPI(title="PhD Hunter Opportunity API",version="1.0.0")
origins=[x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:3000").split(",") if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type"])
class SearchRequest(BaseModel):
 keywords:str=Field(min_length=2,max_length=240)
 sources:list[str]=Field(default_factory=lambda:["scholarshipdb","findaphd"],max_length=2)
 pages:int=Field(default=2,ge=1,le=5)
SOURCES={"scholarshipdb":("https://scholarshipdb.net/scholarships/Program-PhD?page={page}&q={query}","h4 a"),"findaphd":("https://www.findaphd.com/phds/?Keywords={query}&PG={page}",".phd-result__details h4 a")}
def clean(s): return re.sub(r"\\s+"," ",s or "").strip()
async def scrape(client,source,keywords,pages):
 template,selector=SOURCES[source]; found=[]
 for page in range(1,pages+1):
  try:
   response=await client.get(template.format(page=page,query=quote_plus(keywords)),timeout=20);response.raise_for_status();soup=BeautifulSoup(response.text,"html.parser")
   for a in soup.select(selector):
    title=clean(a.get_text(" ",strip=True));url=urljoin(str(response.url),a.get("href",""))
    if title and url.startswith("https://"): found.append({"title":title,"university":"Not listed","country":"Not listed","description":clean(a.parent.get_text(" ",strip=True))[:500],"funding":"Verify official listing","deadline":None,"url":url,"source":source})
  except (httpx.HTTPError,ValueError): continue
 return found
@app.get("/health")
async def health(): return {"status":"ok","service":"phd-hunter-api"}
@app.post("/api/search")
async def search(req:SearchRequest):
 if not req.sources or any(s not in SOURCES for s in req.sources): raise HTTPException(422,"Unsupported source selected")
 async with httpx.AsyncClient(headers={"User-Agent":"PhD-Hunter academic opportunity discovery"},follow_redirects=True) as client:
  batches=await asyncio.gather(*(scrape(client,s,req.keywords,req.pages) for s in req.sources),return_exceptions=True)
 unique={}
 for batch in batches:
  if isinstance(batch,list):
   for item in batch: unique[item["url"]]=item
 return [{"id":str(i),**v} for i,v in enumerate(list(unique.values())[:100])]
