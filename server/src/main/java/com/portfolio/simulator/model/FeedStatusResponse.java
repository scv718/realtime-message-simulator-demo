package com.portfolio.simulator.model;

public record FeedStatusResponse(
        String feedType,
        boolean running,
        String message,
        int activeTargets
) {
}
