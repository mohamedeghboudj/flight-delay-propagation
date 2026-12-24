"""Historical gate departure research."""


def visible(arrival, cutoff, lag=5):
    """All arguments are in UTC minutes. Publication at cutoff is observable."""
    return arrival + lag <= cutoff
