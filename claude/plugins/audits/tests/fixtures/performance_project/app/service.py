import requests


def fetch_all(session, ids):
    out = []
    for i in ids:
        # BUG: a query per id
        out.append(session.query(User).filter(User.id == i).first())
    return out


def ping(url):
    # BUG: no timeout
    return requests.get(url)


def ping_ok(url):
    # TRAP: the timeout is on the next line
    return requests.get(
        url,
        timeout=5,
    )


def warm(session):
    # TRAP: three fixed rounds
    for i in range(3):
        session.execute("SELECT 1")


def listing():
    # BUG: whole table
    return User.objects.all()


def listing_ok():
    # TRAP: sliced
    return User.objects.all()[:50]


def fetch_pages(urls):
    out = []
    for u in urls:
        # BUG: one HTTP round trip per url
        out.append(requests.get(u, timeout=3))
    return out
