package com.portfolio.simulator.service;

import com.portfolio.simulator.model.FeedFrame;
import com.portfolio.simulator.model.FeedStartRequest;
import com.portfolio.simulator.model.FeedStatusResponse;
import com.portfolio.simulator.model.TargetRoute;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.stereotype.Service;

@Service
public class FeedSimulationService {

    private static final int HISTORY_LIMIT = 200;

    private final AtomicLong objectSequence = new AtomicLong(1000);
    private final AtomicLong eventSequence = new AtomicLong(5000);
    private final List<FeedFrame> objectHistory = new ArrayList<>();
    private final List<FeedFrame> eventHistory = new ArrayList<>();

    private volatile boolean objectRunning;
    private volatile boolean eventRunning;
    private volatile int objectTargetCount;
    private volatile int eventTargetCount;

    public synchronized FeedStatusResponse startObjectFeed(FeedStartRequest request) {
        objectRunning = true;
        objectTargetCount = targetCount(request);
        append(objectHistory, nextObjectFrame(request));
        return new FeedStatusResponse("object-feed", true, "Object feed started", objectTargetCount);
    }

    public synchronized FeedStatusResponse stopObjectFeed() {
        objectRunning = false;
        objectTargetCount = 0;
        return new FeedStatusResponse("object-feed", false, "Object feed stopped", objectTargetCount);
    }

    public synchronized FeedStatusResponse startEventFeed(FeedStartRequest request) {
        eventRunning = true;
        eventTargetCount = targetCount(request);
        append(eventHistory, nextEventFrame(request));
        return new FeedStatusResponse("event-feed", true, "Event feed started", eventTargetCount);
    }

    public synchronized FeedStatusResponse stopEventFeed() {
        eventRunning = false;
        eventTargetCount = 0;
        return new FeedStatusResponse("event-feed", false, "Event feed stopped", eventTargetCount);
    }

    public synchronized List<FeedFrame> objectHistory(int limit) {
        if (objectHistory.isEmpty()) {
            append(objectHistory, nextObjectFrame(null));
        }
        return tail(objectHistory, limit);
    }

    public synchronized List<FeedFrame> eventHistory(int limit) {
        if (eventHistory.isEmpty()) {
            append(eventHistory, nextEventFrame(null));
        }
        return tail(eventHistory, limit);
    }

    public synchronized FeedFrame nextObjectStreamFrame() {
        FeedFrame frame = nextObjectFrame(null);
        append(objectHistory, frame);
        return frame;
    }

    public synchronized FeedFrame nextEventStreamFrame() {
        FeedFrame frame = nextEventFrame(null);
        append(eventHistory, frame);
        return frame;
    }

    public synchronized FeedFrame inspectFrame(String frameType) {
        if ("event-feed".equals(frameType)) {
            return nextEventFrame(null);
        }
        return nextObjectFrame(null);
    }

    private FeedFrame nextObjectFrame(FeedStartRequest request) {
        long sequence = objectSequence.incrementAndGet();
        double lat = 37.40 + ((sequence % 7) * 0.02);
        double lon = 127.10 + ((sequence % 5) * 0.03);
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("objectId", "OBJ-" + sequence);
        payload.put("lat", lat);
        payload.put("lon", lon);
        payload.put("alt", 1200.0 + (sequence % 9) * 150.0);
        payload.put("speed", 210.0 + (sequence % 4) * 10.0);
        payload.put("heading", (sequence * 15) % 360);
        payload.put("status", objectRunning ? "active" : "idle");
        payload.put("profile", request != null && request.profile() != null ? request.profile() : "demo");
        payload.put("targetCount", request != null ? targetCount(request) : objectTargetCount);
        return new FeedFrame(sequence, OffsetDateTime.now().toString(), "object-update", payload);
    }

    private FeedFrame nextEventFrame(FeedStartRequest request) {
        long sequence = eventSequence.incrementAndGet();
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("eventId", "EVT-" + sequence);
        payload.put("category", "system-alert");
        payload.put("severity", (sequence % 2 == 0) ? "info" : "warning");
        payload.put("summary", "Synthetic event emitted by the demo generator");
        payload.put("transport", request != null && request.transport() != null ? request.transport() : "udp");
        payload.put("active", eventRunning);
        payload.put("targetCount", request != null ? targetCount(request) : eventTargetCount);
        return new FeedFrame(sequence, OffsetDateTime.now().toString(), "event-notification", payload);
    }

    private static int targetCount(FeedStartRequest request) {
        if (request == null || request.targets() == null) {
            return 0;
        }
        int count = 0;
        for (TargetRoute ignored : request.targets()) {
            count += 1;
        }
        return count;
    }

    private static void append(List<FeedFrame> target, FeedFrame frame) {
        target.add(frame);
        if (target.size() > HISTORY_LIMIT) {
            target.remove(0);
        }
    }

    private static List<FeedFrame> tail(List<FeedFrame> source, int limit) {
        int safeLimit = Math.max(1, Math.min(limit, HISTORY_LIMIT));
        int from = Math.max(0, source.size() - safeLimit);
        return new ArrayList<>(source.subList(from, source.size()));
    }
}
