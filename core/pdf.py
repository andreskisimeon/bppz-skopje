from django.template.loader import render_to_string


def render_pdf(template, context, request):
    """
    HTML print layout -> PDF bytes. The print CSS is inlined and every external URL
    is refused, so the PDF renderer never reads files or the network.
    """
    import weasyprint
    from django.contrib.staticfiles import finders

    css = ""
    for name in ("css/print.css", "css/matrix.css"):
        with open(finders.find(name), encoding="utf-8") as fh:
            css += fh.read() + "\n"
    html = render_to_string(template, {**context, "pdf": True, "print_css": css}, request=request)

    def refuse(url, *args, **kwargs):
        raise ValueError(f"External resource blocked in PDF: {url}")

    return weasyprint.HTML(string=html, url_fetcher=refuse).write_pdf()
