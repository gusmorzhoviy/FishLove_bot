import math
from typing import List, Tuple

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Рассчитывает расстояние между двумя точками в километрах"""
    R = 6371  # Радиус Земли в км
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat/2) * math.sin(delta_lat/2) +
         math.cos(lat1_rad) * math.cos(lat2_rad) *
         math.sin(delta_lon/2) * math.sin(delta_lon/2))
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c

def get_nearby_spots(spots: List[Tuple[float, float]], user_lat: float, user_lon: float, max_distance: float = 50) -> List[int]:
    """Возвращает список ID мест, находящихся в пределах max_distance км"""
    nearby = []
    for spot_id, lat, lon in spots:
        distance = calculate_distance(user_lat, user_lon, lat, lon)
        if distance <= max_distance:
            nearby.append((spot_id, distance))
    
    # Сортируем по расстоянию
    nearby.sort(key=lambda x: x[1])
    return [spot_id for spot_id, _ in nearby]

def format_large_number(num: float) -> str:
    """Форматирует большие числа"""
    if num >= 1000000:
        return f"{num/1000000:.1f}M"
    elif num >= 1000:
        return f"{num/1000:.1f}K"
    else:
        return str(int(num))