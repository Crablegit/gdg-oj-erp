from django import template

register = template.Library()


@register.filter
def report_money(value):
    return f"{value:,}".replace(",", ".") + " đ"


@register.filter
def exam_number(value):
    return f"{value:.5f}".rstrip("0").rstrip(".").replace(".", ",") if value is not None else ""


@register.filter
def exam_date(value):
    return "/".join(reversed(value.split("-")))
