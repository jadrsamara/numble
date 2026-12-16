def any_case_links(get_response):
    """Links work in any letter case: /Games/EASY/ opens /games/easy/. Usernames are left as typed, for find_user to match."""
    def middleware(request):
        is_user_link = request.path_info.lower().startswith("/user/")
        parts = request.path_info.split("/")
        request.path_info = "/".join(part if is_user_link and i == 2 else part.lower() for i, part in enumerate(parts))
        return get_response(request)
    return middleware
