"""Write data/github.json: contribution calendar (last year) and uutils activity for one GitHub user.

Runs in GitHub Actions with the built-in GITHUB_TOKEN (read-only public data plus the
private-contribution counts the user has chosen to show on their profile).
"""
import json, os, sys, time, urllib.error, urllib.request, urllib.parse, datetime

USER = os.environ.get("GH_USER", "SichenLiang")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = sys.argv[1] if len(sys.argv) > 1 else "data/github.json"

def call(url, body=None):
    for attempt in range(4):
        req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
            headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                     "User-Agent": "site-stats"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429, 502, 503) or attempt == 3:
                raise
            time.sleep(20 * (attempt + 1))  # search API rate limit

q = """query($u:String!){user(login:$u){contributionsCollection{
  totalCommitContributions totalPullRequestContributions totalIssueContributions
  totalPullRequestReviewContributions restrictedContributionsCount
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
d = call("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})
cc = d["data"]["user"]["contributionsCollection"]
cal = cc["contributionCalendar"]

def count(q):
    return call("https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 1}))["total_count"]

repos = set()
page = 1
while True:
    r = call("https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": f"author:{USER} org:uutils", "per_page": 100, "page": page}))
    repos.update(i["repository_url"].rsplit("/", 1)[-1] for i in r["items"])
    if len(r["items"]) < 100: break
    page += 1

data = {
    "user": USER,
    "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    "total_last_year": cal["totalContributions"],
    "commits": cc["totalCommitContributions"],
    "pull_requests": cc["totalPullRequestContributions"],
    "issues": cc["totalIssueContributions"],
    "reviews": cc["totalPullRequestReviewContributions"],
    "private_contributions": cc["restrictedContributionsCount"],
    "uutils": {
        "prs": count(f"author:{USER} org:uutils type:pr"),
        "merged": count(f"author:{USER} org:uutils type:pr is:merged"),
        "issues": count(f"author:{USER} org:uutils type:issue"),
        "repos": len(repos),
    },
    "weeks": [[[day["date"], day["contributionCount"]] for day in w["contributionDays"]] for w in cal["weeks"]],
}
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
with open(OUT + ".tmp", "w") as f:
    json.dump(data, f, separators=(",", ":"))
os.replace(OUT + ".tmp", OUT)  # never leave a half-written file
print(json.dumps({k: v for k, v in data.items() if k != "weeks"}))
