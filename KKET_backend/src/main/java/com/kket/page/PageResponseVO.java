package com.kket.page;

import java.util.List;

import lombok.Data;

@Data
public class PageResponseVO<T> {
    private List<T> list;
    private int totalCount;
    private int totalPage;
    private int startPage;
    private int endPage;
    private int pageNo;
    private int size;

    public PageResponseVO(int pageNo, List<T> list, int totalCount, int size) {
        this.totalCount = totalCount;
        this.pageNo = pageNo;
        this.list = list;
        this.size = size;

        totalPage = (int) Math.ceil((double) totalCount / size);
        startPage = ((pageNo - 1) / 10) * 10 + 1;
        endPage = ((pageNo - 1) / 10) * 10 + 10;
        if (endPage > totalPage) {
            endPage = totalPage;
        }
    }

    public boolean isPrev() {
        return startPage != 1;
    }

    public boolean isNext() {
        return totalPage != endPage;
    }
}
