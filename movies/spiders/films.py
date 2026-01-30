import re
import scrapy


class FilmsSpider(scrapy.Spider):
    name = "films"
    allowed_domains = ["ru.wikipedia.org"]

    start_urls = [
        # Вариант 1: по алфавиту
        "https://ru.wikipedia.org/wiki/Категория:Фильмы_по_алфавиту",

        # Вариант 2: по годам (если хочешь этот вариант — раскомментируй строку ниже,
        # а строку выше закомментируй)
        # "https://ru.wikipedia.org/wiki/Категория:Фильмы_по_годам",
    ]

    custom_settings = {
        "DOWNLOAD_DELAY": 0.7,
        "ROBOTSTXT_OBEY": True,
        "FEED_EXPORT_ENCODING": "utf-8",
    }

    def parse(self, response):
        # 1) ссылки на статьи (фильмы) — ограничим первыми 30 для теста
        for i, href in enumerate(response.css("#mw-pages a::attr(href)").getall()):
            if i >= 100:
                break

            if href.startswith("/wiki/") and not any(x in href for x in [":", "#"]):
                yield response.follow(href, callback=self.parse_movie)

        # 2) подкатегории
        for href in response.css("#mw-subcategories a::attr(href)").getall():
            if href.startswith("/wiki/"):
                yield response.follow(href, callback=self.parse)

        # 3) пагинация
        next_page = response.css("#mw-pages a:contains('Следующая страница')::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)

    def parse_movie(self, response):
        # Название: сначала новый заголовок, потом обычный h1, потом <title>
        title = (
            response.css("span.mw-page-title-main::text").get()
            or response.css("h1#firstHeading::text").get()
            or response.css("title::text").get()
        )

        # если взяли <title>, там будет "Название — Википедия"
        if title and " — " in title:
            title = title.split(" — ")[0]
        title = self.clean(title)

        genre = self.extract_infobox_value(response, ["Жанр", "Жанры"])
        director = self.extract_infobox_value(response, ["Режиссёр", "Режиссер"])
        country = self.extract_infobox_value(response, ["Страна", "Страны"])

        year = self.extract_infobox_value(response, ["Год"])
        if not year:
            date_out = self.extract_infobox_value(response, ["Дата выхода", "Премьера"])
            year = self.find_year(date_out)

        # url НЕ выдаём (по твоей просьбе)
        yield {
            "title": title,
            "genre": genre,
            "director": director,
            "country": country,
            "year": year,
        }

    def extract_infobox_value(self, response, keys):
        """
        Вытаскивает значение из инфобокса (таблица class=infobox) по ключам.
        """
        for key in keys:
            td = response.xpath(
                f"//table[contains(@class,'infobox')]"
                f"//tr[th[normalize-space()='{key}']]/td"
            )
            if td:
                parts = td.xpath(".//text()[normalize-space()]").getall()
                value = self.clean(", ".join(parts))
                if value:
                    return value
        return ""

    def find_year(self, text):
        if not text:
            return ""
        m = re.search(r"(18|19|20)\d{2}", text)
        return m.group(0) if m else ""

    def clean(self, s):
        if not s:
            return ""
        return re.sub(r"\s+", " ", s).strip(" \n\t\r,;")
