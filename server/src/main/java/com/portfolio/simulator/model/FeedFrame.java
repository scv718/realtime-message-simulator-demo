package com.portfolio.simulator.model;

import java.util.Map;

public record FeedFrame(
        long id,
        String timestamp,
        String type,
        Map<String, Object> payload
) {
}
