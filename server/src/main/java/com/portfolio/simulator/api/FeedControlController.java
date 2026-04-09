package com.portfolio.simulator.api;

import com.portfolio.simulator.model.FeedStartRequest;
import com.portfolio.simulator.model.FeedStatusResponse;
import com.portfolio.simulator.model.FeedStopRequest;
import com.portfolio.simulator.model.FrameInspectRequest;
import com.portfolio.simulator.model.FeedFrame;
import com.portfolio.simulator.service.FeedSimulationService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class FeedControlController {

    private final FeedSimulationService service;

    public FeedControlController(FeedSimulationService service) {
        this.service = service;
    }

    @PostMapping("/object-feed/start")
    public ResponseEntity<FeedStatusResponse> startObjectFeed(@RequestBody(required = false) FeedStartRequest request) {
        return ResponseEntity.ok(service.startObjectFeed(request));
    }

    @PostMapping("/object-feed/stop")
    public ResponseEntity<FeedStatusResponse> stopObjectFeed(@RequestBody(required = false) FeedStopRequest request) {
        return ResponseEntity.ok(service.stopObjectFeed());
    }

    @PostMapping("/event-feed/start")
    public ResponseEntity<FeedStatusResponse> startEventFeed(@RequestBody(required = false) FeedStartRequest request) {
        return ResponseEntity.ok(service.startEventFeed(request));
    }

    @PostMapping("/event-feed/stop")
    public ResponseEntity<FeedStatusResponse> stopEventFeed(@RequestBody(required = false) FeedStopRequest request) {
        return ResponseEntity.ok(service.stopEventFeed());
    }

    @PostMapping("/frame/inspect")
    public ResponseEntity<FeedFrame> inspectFrame(@RequestBody(required = false) FrameInspectRequest request) {
        String frameType = request != null ? request.frameType() : "object-feed";
        return ResponseEntity.ok(service.inspectFrame(frameType));
    }
}
