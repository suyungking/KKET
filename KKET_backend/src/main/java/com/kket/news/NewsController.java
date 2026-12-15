package com.kket.news;

import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import lombok.RequiredArgsConstructor;

@RestController
@RequestMapping("news")
@RequiredArgsConstructor
public class NewsController {
    private final NewsService newsService;

    /** section: market(증권) / industry(산업) / economy(경제) */
    @GetMapping
    public List<NewsService.NewsItem> news(@RequestParam(name = "section", defaultValue = "market") String section) {
        return newsService.getNews(section);
    }
}
