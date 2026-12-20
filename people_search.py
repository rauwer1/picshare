"""People search and recommendations for the public directory."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from data.posts import Post
from data.social import Follow
from data.users import User


def normalize(value):
    return " ".join((value or "").casefold().lstrip("@").split())


def searchable_names(user):
    return [normalize(user.username), normalize(user.name), normalize(user.surname),
            normalize(f"{user.name or ''} {user.surname or ''}")]


def find_people(users, query):
    query = normalize(query)
    if not query:
        return []
    def score(user):
        names = searchable_names(user)
        if query in names:
            return 3
        if any(name.startswith(query) for name in names if name):
            return 2
        if all(any(part in name for name in names) for part in query.split()):
            return 1
        return 0
    ranked = [(score(user), user) for user in users]
    return [user for rank, user in sorted(ranked, key=lambda pair: (-pair[0], normalize(pair[1].username), pair[1].id)) if rank]


def recommend_people(db, users, matches, query, viewer):
    outgoing, incoming = defaultdict(set), defaultdict(set)
    for follow in db.query(Follow).all():
        outgoing[follow.follower_id].add(follow.following_id)
        incoming[follow.following_id].add(follow.follower_id)
    post_counts = Counter(post.user_id for post in db.query(Post).all())
    excluded = {user.id for user in matches} | outgoing[viewer] | {viewer}
    reference = matches[0].id if matches else None
    def score(user):
        overlap = 0
        if reference:
            overlap += 4 * len(outgoing[user.id] & outgoing[reference])
            overlap += 3 * len(incoming[user.id] & incoming[reference])
        if viewer:
            overlap += 2 * len(outgoing[user.id] & outgoing[viewer])
            overlap += len(incoming[user.id] & incoming[viewer])
        similarity = max((SequenceMatcher(None, normalize(query), name).ratio()
                          for name in searchable_names(user) if name), default=0) if query else 0
        return (-overlap, -similarity, -len(incoming[user.id]), -post_counts[user.id],
                normalize(user.username), user.id)
    return sorted((user for user in users if user.id not in excluded), key=score)[:6], outgoing[viewer]
