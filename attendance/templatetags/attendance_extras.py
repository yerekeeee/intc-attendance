from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Позволяет получать значение из словаря по ключу-переменной."""
    return dictionary.get(key)

# --- ДОБАВЬТЕ ЭТОТ НОВЫЙ ФИЛЬТР ---
@register.filter(name='to_css_width')
def to_css_width(value):
    return str(value).replace(',', '.')