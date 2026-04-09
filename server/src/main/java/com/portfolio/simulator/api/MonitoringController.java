package com.portfolio.simulator.api;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.portfolio.simulator.model.FeedFrame;
import com.portfolio.simulator.service.FeedSimulationService;
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
@RequestMapping("/api/monitor")
public class MonitoringController {

    private static final int DEFAULT_LIMIT = 20;
    private static final int STREAM_EVENT_COUNT = 5;

    private final FeedSimulationService service;
    private final ObjectMapper objectMapper;

    public MonitoringController(FeedSimulationService service, ObjectMapper objectMapper) {
        this.service = service;
        this.objectMapper = objectMapper;
    }

    @GetMapping("/object-feed/history")
    public ResponseEntity<List<FeedFrame>> objectHistory(@RequestParam(defaultValue = "20") int limit) {
        return ResponseEntity.ok(service.objectHistory(safeLimit(limit)));
    }

    @GetMapping("/event-feed/history")
    public ResponseEntity<List<FeedFrame>> eventHistory(@RequestParam(defaultValue = "20") int limit) {
        return ResponseEntity.ok(service.eventHistory(safeLimit(limit)));
    }

    @GetMapping(path = "/object-feed/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public StreamingResponseBody objectStream() {
        return outputStream -> writeFrames(outputStream, true);
    }

    @GetMapping(path = "/event-feed/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public StreamingResponseBody eventStream() {
        return outputStream -> writeFrames(outputStream, false);
    }

    private void writeFrames(java.io.OutputStream outputStream, boolean objectFeed) throws IOException {
        for (int index = 0; index < STREAM_EVENT_COUNT; index++) {
            FeedFrame frame = objectFeed ? service.nextObjectStreamFrame() : service.nextEventStreamFrame();
            String eventName = objectFeed ? "object-feed" : "event-feed";
            outputStream.write(("event: " + eventName + "\n").getBytes());
            outputStream.write(("id: " + frame.id() + "\n").getBytes());
            outputStream.write(("data: " + toJson(frame) + "\n\n").getBytes());
            outputStream.flush();
            sleepBriefly();
        }
    }

    private String toJson(FeedFrame frame) throws JsonProcessingException {
        return objectMapper.writeValueAsString(frame);
    }

    private static void sleepBriefly() throws IOException {
        try {
            Thread.sleep(Duration.ofMillis(800));
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IOException("Streaming interrupted", exception);
        }
    }

    private static int safeLimit(int limit) {
        return Math.max(1, Math.min(limit, DEFAULT_LIMIT));
    }
}
