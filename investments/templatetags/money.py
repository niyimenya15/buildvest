from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def currency(value):
    try:
        value = Decimal(value)
    except Exception:
        value = Decimal('0')
    return f'TZS {value:,.0f}'


@register.filter
def pct(value):
    try:
        value = Decimal(value)
    except Exception:
        value = Decimal('0')
    if value == value.to_integral():
        return f'{int(value)}%'
    return f'{value:.2f}%'


@register.filter
def add_class(field, css):
    return field.as_widget(attrs={**field.field.widget.attrs, 'class': css})

@register.filter
def mul(value, factor):
    try:
        return Decimal(value) * Decimal(str(factor))
    except Exception:
        return Decimal('0')
