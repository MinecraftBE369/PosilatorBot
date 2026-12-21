def chunk_list(lst, n):
    """Разбивает список на группы по n элементов."""
    for i in range(0, len(lst), n):
        yield lst[i:i + n]