package com.portfolio.simulator.model;

import java.util.List;

public record FeedStartRequest(
        List<TargetRoute> targets,
        int runSeconds,
        int batchSize,
        int maxObjects,
        String profile,
        String transport
) {
}
