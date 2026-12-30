from play import owner_stats, tracking


def stats(get_response):
    """/stats/ exists only for the owner: for anyone else no such address is registered, so they get the site's own 404."""
    def middleware(request):
        if request.path_info.startswith("/stats") and owner_stats.is_owner(request):
            request.urlconf = "play.owner_urls"
        response = get_response(request)
        tracking.count_open(request, response)
        return response
    return middleware
