package com.kket.news;

import java.io.ByteArrayInputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import javax.xml.parsers.DocumentBuilderFactory;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

/**
 * 연합뉴스 RSS 를 읽어 10분간 재사용.
 * 이용 조건(비상업적·개인 용도, https://www.yna.co.kr/rss/index)에 맞춰 제목·시각·원문 링크만 전달한다.
 */
@Service
public class NewsService {
    private static final Map<String, String> FEEDS = Map.of(
            "market", "https://www.yna.co.kr/rss/market.xml",
            "industry", "https://www.yna.co.kr/rss/industry.xml",
            "economy", "https://www.yna.co.kr/rss/economy.xml");
    private static final long CACHE_MILLIS = 10 * 60 * 1000L;
    private static final int MAX_ITEMS = 10;

    /** 행사·인사 알림은 뺌 */
    private static final List<String> SKIP_PREFIXES = List.of("[게시판]", "[동정]", "[인사]", "[부고]");

    public record NewsItem(String title, String link, String publishedAt) {}

    private record Cached(List<NewsItem> items, long loadedAt) {}

    private final Map<String, Cached> cache = new ConcurrentHashMap<>();
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

    public List<NewsItem> getNews(String section) {
        if (!FEEDS.containsKey(section)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "없는 분류입니다.");
        }
        Cached cached = cache.get(section);
        if (cached != null && System.currentTimeMillis() - cached.loadedAt() < CACHE_MILLIS) {
            return cached.items();
        }
        try {
            List<NewsItem> items = load(FEEDS.get(section));
            cache.put(section, new Cached(items, System.currentTimeMillis()));
            return items;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (Exception e) {
            // 가져오지 못하면 아래에서 이전 결과를 그대로 사용
        }
        if (cached != null) {
            return cached.items();
        }
        throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "뉴스를 가져오지 못했습니다.");
    }

    private List<NewsItem> load(String url) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(8)).build();
        HttpResponse<byte[]> response = http.send(request, HttpResponse.BodyHandlers.ofByteArray());
        if (response.statusCode() != 200) {
            throw new IllegalStateException("RSS " + response.statusCode());
        }
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        NodeList nodes = factory.newDocumentBuilder()
                .parse(new ByteArrayInputStream(response.body()))
                .getElementsByTagName("item");

        List<NewsItem> items = new ArrayList<>();
        for (int i = 0; i < nodes.getLength() && items.size() < MAX_ITEMS; i++) {
            Element item = (Element) nodes.item(i);
            String title = text(item, "title");
            String link = text(item, "link");
            if (!title.isEmpty() && link.startsWith("https://")
                    && SKIP_PREFIXES.stream().noneMatch(title::startsWith)) {
                items.add(new NewsItem(title, link, toIso(text(item, "pubDate"))));
            }
        }
        if (items.isEmpty()) {
            throw new IllegalStateException("RSS 항목 없음");
        }
        return List.copyOf(items);
    }

    private static String text(Element item, String tag) {
        NodeList found = item.getElementsByTagName(tag);
        return found.getLength() == 0 ? "" : found.item(0).getTextContent().trim();
    }

    private static String toIso(String rfc1123) {
        try {
            return ZonedDateTime.parse(rfc1123, DateTimeFormatter.RFC_1123_DATE_TIME).toOffsetDateTime().toString();
        } catch (Exception e) {
            return "";
        }
    }
}
