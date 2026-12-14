from django.core.paginator import Paginator


MAX_PAGE_SIZE = 100
PAGE_SIZES = ("10", "20", "50", "100")


def paginate(request, items):
    page_size = request.GET.get("page_size", "10")
    if page_size == "all":
        page_size = str(MAX_PAGE_SIZE)
    if page_size not in PAGE_SIZES:
        page_size = "10"
    params = request.GET.copy()
    params.pop("page", None)
    params.pop("page_size", None)
    query_params = params.urlencode()
    page_obj = Paginator(items, int(page_size)).get_page(request.GET.get("page", 1))
    return page_obj.object_list, page_obj, page_size, query_params
