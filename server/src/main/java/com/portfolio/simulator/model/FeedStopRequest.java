package com.portfolio.simulator.model;

import java.util.List;

public record FeedStopRequest(
        List<TargetRoute> targets
) {
}
