package com.portfolio.simulator.model;

public record TargetRoute(
        String destinationHost,
        String localIp,
        int port
) {
}
