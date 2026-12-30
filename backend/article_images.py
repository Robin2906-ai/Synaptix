"""Publisher-supplied article image metadata only. Never fetch image bytes.

Allow known publisher/CDN domains, not arbitrary URLs in RSS or HN posts.
The optional backfill fetches bounded HTML only from known publisher hosts.
"""
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

PUBLISHERS = {
    "Ars Technica": ("arstechnica.com", "www.arstechnica.com"),
    "OpenAI": ("openai.com", "www.openai.com"),
    "Google AI": ("blog.google", "www.blog.google", "blog.google.com"),
    "TechCrunch": ("techcrunch.com", "www.techcrunch.com"),
    "The Verge": ("theverge.com", "www.theverge.com"),
    "Wired": ("wired.com", "www.wired.com"),
    "Apple": ("apple.com", "www.apple.com"),
    "Anthropic": ("anthropic.com", "www.anthropic.com"),
    "GitHub Blog": ("github.blog", "blog.github.com"),
    "Microsoft": ("news.microsoft.com", "blogs.microsoft.com", "www.microsoft.com"),
    "NVIDIA": ("blogs.nvidia.com", "developer.nvidia.com", "nvidianews.nvidia.com"),
    "Krebs on Security": ("krebsonsecurity.com", "www.krebsonsecurity.com"),
    "IEEE Spectrum": ("spectrum.ieee.org",),
    "Semiconductor Engineering": ("semiengineering.com", "www.semiengineering.com"),
    "NASA": ("www.nasa.gov", "science.nasa.gov"),
    "Engadget": ("www.engadget.com",),
    "MIT Technology Review": ("www.technologyreview.com",),
    "Google DeepMind": ("deepmind.google",),
    "Google Research": ("research.google",),
    "MIT News": ("news.mit.edu",),
    "AWS Machine Learning": ("aws.amazon.com",),
    "Meta Engineering": ("engineering.fb.com",),
    "Stack Overflow": ("stackoverflow.blog",),
    "Cloudflare": ("blog.cloudflare.com",),
    "Tom's Hardware": ("www.tomshardware.com",),
    "ServeTheHome": ("www.servethehome.com",),
    "The Robot Report": ("www.therobotreport.com",),
    "Quanta Magazine": ("www.quantamagazine.org",),
    "Hugging Face": ("huggingface.co",),
    "MacRumors": ("www.macrumors.com",),
    "New Atlas": ("newatlas.com",),
    "InfoQ": ("www.infoq.com",),
    "The Hacker News": ("thehackernews.com",),
    "SecurityWeek": ("www.securityweek.com",),
    "EFF": ("www.eff.org",),
    "Space.com": ("www.space.com",),
    "CleanTechnica": ("cleantechnica.com",),
    "Google Cloud": ("cloud.google.com",),
    "Android Developers": ("developer.android.com",),
    "Apple Developer": ("developer.apple.com",),
    "Apple Machine Learning": ("machinelearning.apple.com",),
    "WebKit": ("webkit.org",),
    "Windows": ("blogs.windows.com",),
    "PlayStation": ("blog.playstation.com",),
    "Meta": ("about.fb.com",),
    "TechRadar": ("www.techradar.com",),
    "AppleInsider": ("appleinsider.com",),
    "SlashGear": ("www.slashgear.com",),
    "TechSpot": ("www.techspot.com",),
    "Hackaday": ("hackaday.com",),
    "Tech.eu": ("tech.eu",),
    "The Next Web": ("thenextweb.com",),
    "Universe Today": ("www.universetoday.com",),
    "MarkTechPost": ("www.marktechpost.com",),
    "Help Net Security": ("www.helpnetsecurity.com",),
    "Droid Life": ("www.droid-life.com",),
}
MEDIA_HOSTS = {
    "Ars Technica": (*PUBLISHERS["Ars Technica"], "cdn.arstechnica.net", "images.arstechnica.net"),
    "OpenAI": (*PUBLISHERS["OpenAI"], "images.openai.com", "cdn.openai.com", "images.ctfassets.net"),
    "Google AI": (*PUBLISHERS["Google AI"], "storage.googleapis.com", "lh3.googleusercontent.com", "www.gstatic.com"),
    "TechCrunch": PUBLISHERS["TechCrunch"],
    "The Verge": (*PUBLISHERS["The Verge"], "platform.theverge.com", "cdn.vox-cdn.com"),
    "Wired": (*PUBLISHERS["Wired"], "media.wired.com"),
    "Apple": (*PUBLISHERS["Apple"], "images.apple.com"),
    "Anthropic": (*PUBLISHERS["Anthropic"], "cdn.sanity.io"),
    "GitHub Blog": PUBLISHERS["GitHub Blog"],
    "Microsoft": (*PUBLISHERS["Microsoft"], "cdn-dynmedia-1.microsoft.com"),
    "NVIDIA": (*PUBLISHERS["NVIDIA"], "images.nvidia.com"),
    "Krebs on Security": PUBLISHERS["Krebs on Security"],
    "IEEE Spectrum": PUBLISHERS["IEEE Spectrum"],
    "Semiconductor Engineering": PUBLISHERS["Semiconductor Engineering"],
    "NASA": PUBLISHERS["NASA"],
    "Engadget": PUBLISHERS["Engadget"],
    "MIT Technology Review": (*PUBLISHERS["MIT Technology Review"], "wp.technologyreview.com"),
    "Google DeepMind": (*PUBLISHERS["Google DeepMind"], "lh3.googleusercontent.com"),
    "Google Research": (*PUBLISHERS["Google Research"], "storage.googleapis.com"),
    "MIT News": PUBLISHERS["MIT News"],
    "AWS Machine Learning": (*PUBLISHERS["AWS Machine Learning"], "d2908q01vomqb2.cloudfront.net"),
    "Meta Engineering": PUBLISHERS["Meta Engineering"],
    "Stack Overflow": (*PUBLISHERS["Stack Overflow"], "cdn.stackoverflow.co"),
    "Cloudflare": PUBLISHERS["Cloudflare"],
    "Tom's Hardware": (*PUBLISHERS["Tom's Hardware"], "cdn.mos.cms.futurecdn.net"),
    "ServeTheHome": PUBLISHERS["ServeTheHome"],
    "The Robot Report": PUBLISHERS["The Robot Report"],
    "Quanta Magazine": PUBLISHERS["Quanta Magazine"],
    "Hugging Face": (*PUBLISHERS["Hugging Face"], "cdn-uploads.huggingface.co"),
    "MacRumors": (*PUBLISHERS["MacRumors"], "images.macrumors.com"),
    "New Atlas": (*PUBLISHERS["New Atlas"], "assets.newatlas.com"),
    "InfoQ": (*PUBLISHERS["InfoQ"], "res.infoq.com"),
    "The Hacker News": (*PUBLISHERS["The Hacker News"], "blogger.googleusercontent.com"),
    "SecurityWeek": PUBLISHERS["SecurityWeek"],
    "EFF": PUBLISHERS["EFF"],
    "Space.com": (*PUBLISHERS["Space.com"], "cdn.mos.cms.futurecdn.net"),
    "CleanTechnica": PUBLISHERS["CleanTechnica"],
    "Google Cloud": (*PUBLISHERS["Google Cloud"], "storage.googleapis.com"),
    "Android Developers": PUBLISHERS["Android Developers"],
    "Apple Developer": PUBLISHERS["Apple Developer"],
    "Apple Machine Learning": (*PUBLISHERS["Apple Machine Learning"], "mlr.cdn-apple.com"),
    "WebKit": PUBLISHERS["WebKit"],
    "Windows": (*PUBLISHERS["Windows"], "winblogs.thesourcemediaassets.com"),
    "PlayStation": PUBLISHERS["PlayStation"],
    "Meta": PUBLISHERS["Meta"],
    "TechRadar": (*PUBLISHERS["TechRadar"], "cdn.mos.cms.futurecdn.net"),
    "AppleInsider": (*PUBLISHERS["AppleInsider"], "media.appleinsider.com"),
    "SlashGear": PUBLISHERS["SlashGear"],
    "TechSpot": PUBLISHERS["TechSpot"],
    "Hackaday": PUBLISHERS["Hackaday"],
    "Tech.eu": (*PUBLISHERS["Tech.eu"], "cdn.tech.eu"),
    "The Next Web": (*PUBLISHERS["The Next Web"], "media.thenextweb.com"),
    "Universe Today": PUBLISHERS["Universe Today"],
    "MarkTechPost": PUBLISHERS["MarkTechPost"],
    "Help Net Security": (*PUBLISHERS["Help Net Security"], "img.helpnetsecurity.com"),
    "Droid Life": PUBLISHERS["Droid Life"],
}


def _https_url(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 4000:
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in value) or "\\" in value:
        return None
    try:
        result = urlsplit(value.strip())
        if result.scheme != "https" or not result.hostname or result.username or result.password or result.port not in (None, 443):
            return None
        return result
    except ValueError:
        return None


def publisher_for(article_url):
    parsed = _https_url(article_url)
    if parsed:
        return next((name for name, hosts in PUBLISHERS.items() if parsed.hostname in hosts), None)
    return None


def safe_image_url(value, article_url):
    publisher = publisher_for(article_url)
    if not publisher or not isinstance(value, str):
        return None
    try:
        resolved = urljoin(article_url, value.strip())
    except ValueError:
        return None
    parsed = _https_url(resolved)
    if not parsed or parsed.hostname not in MEDIA_HOSTS[publisher] or parsed.fragment:
        return None
    path = parsed.path.lower()
    if not path or path == "/" or any(x in path for x in ("pixel", "tracking", "favicon", "logo", "avatar", ".svg")):
        return None
    if parsed.hostname == "storage.googleapis.com" and not path.startswith(("/gweb-uniblog-publish-prod/", "/gweb-research2023-media/")):
        return None
    return resolved


class _ImageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.primary = []
        self.twitter = []
        self.inline = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            kind = (attrs.get("property") or attrs.get("name") or "").lower()
            if kind in ("og:image", "og:image:secure_url"):
                self.primary.append(attrs.get("content"))
            elif kind in ("twitter:image", "twitter:image:src"):
                self.twitter.append(attrs.get("content"))
        elif tag == "img":
            for side in ("width", "height"):
                value = attrs.get(side) or ""
                if value.isdigit() and int(value) < 80:
                    return
            self.inline.append(attrs.get("src") or attrs.get("data-src"))


def image_from_html(html, article_url, *, metadata_only=False):
    if not isinstance(html, str):
        return None
    parser = _ImageParser()
    try:
        parser.feed(html[:1024 * 1024])
    except (ValueError, AssertionError):
        return None
    candidates = parser.primary + parser.twitter + ([] if metadata_only else parser.inline)
    return next((image for value in candidates if (image := safe_image_url(value, article_url))), None)


def image_from_entry(entry, article_url):
    for key in ("media_content", "media_thumbnail", "enclosures"):
        for item in entry.get(key) or []:
            if not isinstance(item, dict):
                continue
            kind = item.get("type") or ""
            if not isinstance(kind, str):
                continue
            medium = item.get("medium") or ""
            if (kind and not kind.startswith("image/")) or (medium and medium != "image"):
                continue
            if any(str(item.get(side, "")).isdigit() and int(item[side]) < 80 for side in ("height", "width")):
                continue
            image = safe_image_url(item.get("url") or item.get("href"), article_url)
            if image:
                return image
    for value in [entry.get("summary"), entry.get("description"), *[part.get("value") for part in (entry.get("content") or []) if isinstance(part, dict)]]:
        if image := image_from_html(value, article_url):
            return image
    return None


class PublisherRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Do not follow redirects to arbitrary HN links, tracking or private hosts.
        if not publisher_for(newurl) or publisher_for(newurl) != publisher_for(req.full_url):
            raise ValueError("Redirect outside publisher allowlist")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_publisher_image(article_url):
    if not publisher_for(article_url):
        return None
    request = Request(article_url, headers={"User-Agent": "Synaptix RSS reader/1.1", "Accept": "text/html"})
    with build_opener(PublisherRedirects()).open(request, timeout=7) as response:
        if not publisher_for(response.geturl()) or publisher_for(response.geturl()) != publisher_for(article_url):
            return None
        if response.headers.get_content_type() != "text/html":
            return None
        html = response.read(1024 * 1024).decode("utf-8", errors="replace")
        return image_from_html(html, response.geturl(), metadata_only=True)
