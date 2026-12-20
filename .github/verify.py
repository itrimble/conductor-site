"""Validate the actual static product site, including the hydrated assets."""
import json
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

root=Path(sys.argv[1]).resolve()
host="conductor.remnantsecurity.com"
origin="https://"+host+"/"
assert (root/"CNAME").read_text().strip()==host
assert (root/".nojekyll").is_file()
assert origin+"sitemap.xml" in (root/"robots.txt").read_text()
locations={n.text for n in ET.parse(root/"sitemap.xml").iter() if n.tag.endswith("}loc")}
assert locations=={origin,origin+"guide/"}
preview=False
class Page(HTMLParser):
    def __init__(self,url):
        super().__init__()
        self.base_url=url
        self.titles=0
        self.ids=set()
        self.anchors=[]
        self.canonical=""
        self.meta={}
        self.sizes=set()
    def handle_starttag(self,name,attrs):
        attrs=dict(attrs)
        if name=="h1":self.titles+=1
        if name=="img":
            assert set(("width","height","alt","src"))<=attrs.keys() and attrs["src"],attrs
        if name=="meta":self.meta[attrs.get("name",attrs.get("property"))]=attrs.get("content","")
        if name=="link" and attrs.get("rel")=="canonical":self.canonical=attrs.get("href")
        if "id" in attrs:
            assert attrs["id"] not in self.ids
            self.ids.add(attrs["id"])
        for key in ("src","data-src","poster","href"):
            if key not in attrs:continue
            raw=attrs[key]
            assert raw and not raw.startswith(("http:","javascript:","//")),raw
            if raw.startswith("#"): self.anchors.append(raw[1:])
            target=urlparse(urljoin(self.base_url,raw))
            if target.hostname!=host:
                assert name=="a" and target.scheme in ("mailto","https"),(name,target)
                continue
            path=(root/target.path.lstrip("/")).resolve()
            if target.path.endswith("/"):path=path/"index.html"
            assert path.is_relative_to(root) and path.is_file(),target
for url in sorted(locations):
    path=root/urlparse(url).path.lstrip("/")/"index.html"
    data=path.read_text()
    page=Page(url)
    page.feed(data)
    assert page.titles==1 and page.canonical==url
    assert not set(page.anchors)-page.ids,(set(page.anchors)-page.ids)
    assert page.meta["twitter:card"]=="summary_large_image" and page.meta["og:url"]==url
    assert page.meta["og:image"]==origin+"og-image.png"
    for name in ("og:title","og:type","og:description","og:image:alt","twitter:image","description"):
        assert page.meta[name],name
    if url==origin:
        obj=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',data,re.S).group(1))
        assert obj["@type"]=="SoftwareApplication" and str(obj["offers"]["price"])=="0" and obj["url"]==origin
        assert "Conductor-macos-arm64.zip" in data and "Conductor-windows-x86_64.exe" in data and "conductor-linux-x86_64" in data
    assert "{{" not in data and "placeholder" not in data.lower()
    for m in re.findall(r'https://github.com/itrimble/conductor-fleet/releases/download/([^"<> ]+)',data):
        assert re.fullmatch(r'v\d+\.\d+\.\d+/[A-Za-z0-9_.-]+',m),m
for path in root.rglob("*"):
    assert not path.is_symlink() and path.name not in (".env",".DS_Store",".git") and path.suffix not in (".map",".key",".py")
    if path.suffix in {".html",".js",".ts",".css",".json"}:
        s=path.read_text()
        assert not re.search(r"(/Users/\w+|/Volumes/|\b(?:strix1|strix2|aimacmini|omarchy)\b|\.ts\.net)",s,re.I),path
if not preview:
    a=(root/"og-image.png").read_bytes()
    assert a[:8]==b"\x89PNG\r\n\x1a\n" and struct.unpack(">II",a[16:24])==(1200,630)
media=sum(x.stat().st_size for x in root.rglob("*") if x.suffix in (".webp",".webm",".mp4",".png"))
assert media < 15_000_000
for stem in ("dispatch","tour"):
    for ext in (".mp4",".webm","-poster.webp"):
        assert 0<(root/"media"/(stem+ext)).stat().st_size<3_000_000
print("Validated product and guide:",len(locations),"pages,", media, "bytes of media")
