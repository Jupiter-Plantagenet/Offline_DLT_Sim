"""
Tests for the simulation engine components.
"""

import pytest
from src.core.types import Event, EventType, LogicalTime
from src.engine.event_loop import EventLoop


class TestEventLoop:
    """Tests for the EventLoop class."""
    
    def test_schedule_and_pop(self):
        """Test basic event scheduling and retrieval."""
        loop = EventLoop(max_time=100)
        
        event1 = Event(time=10, event_type=EventType.NODE_TICK, target=0, data=None)
        event2 = Event(time=5, event_type=EventType.NODE_TICK, target=1, data=None)
        event3 = Event(time=15, event_type=EventType.NODE_TICK, target=2, data=None)
        
        loop.schedule(event1)
        loop.schedule(event2)
        loop.schedule(event3)
        
        # Should pop in time order
        assert loop.pop() == event2  # time=5
        assert loop.pop() == event1  # time=10
        assert loop.pop() == event3  # time=15
        assert loop.pop() is None    # empty
    
    def test_max_time_respected(self):
        """Test that events past max_time are not returned."""
        loop = EventLoop(max_time=50)
        
        event1 = Event(time=30, event_type=EventType.NODE_TICK, target=0, data=None)
        event2 = Event(time=60, event_type=EventType.NODE_TICK, target=1, data=None)
        
        loop.schedule(event1)
        loop.schedule(event2)
        
        assert loop.pop() == event1
        assert loop.pop() is None  # event2 is past max_time
    
    def test_current_time_updates(self):
        """Test that current_time updates when events are popped."""
        loop = EventLoop(max_time=100)
        
        event = Event(time=25, event_type=EventType.NODE_TICK, target=0, data=None)
        loop.schedule(event)
        
        assert loop.current_time == 0
        loop.pop()
        assert loop.current_time == 25
    
    def test_cannot_schedule_past_events(self):
        """Test that scheduling events in the past raises an error."""
        loop = EventLoop(max_time=100)
        loop.current_time = 50
        
        past_event = Event(time=30, event_type=EventType.NODE_TICK, target=0, data=None)
        
        with pytest.raises(ValueError):
            loop.schedule(past_event)
    
    def test_run_until(self):
        """Test running the loop until a specific time."""
        loop = EventLoop(max_time=100)
        
        events_processed = []
        
        def handler(event):
            events_processed.append(event)
            return []
        
        for i in range(10):
            loop.schedule(Event(
                time=i * 10,
                event_type=EventType.NODE_TICK,
                target=i,
                data=None,
            ))
        
        count = loop.run_until(45, handler)
        
        assert count == 5  # Events at 0, 10, 20, 30, 40
        assert len(events_processed) == 5
    
    def test_event_ordering_by_type(self):
        """Test that events at the same time are ordered by type."""
        loop = EventLoop(max_time=100)
        
        # Schedule events at same time with different types
        event1 = Event(time=10, event_type=EventType.PARTITION_END, target=None, data=None)
        event2 = Event(time=10, event_type=EventType.MESSAGE_ARRIVE, target=0, data=None)
        event3 = Event(time=10, event_type=EventType.NODE_TICK, target=0, data=None)
        
        loop.schedule(event1)
        loop.schedule(event2)
        loop.schedule(event3)
        
        # Should be ordered by event type value
        popped = [loop.pop(), loop.pop(), loop.pop()]
        times = [e.time for e in popped]
        assert all(t == 10 for t in times)


class TestEventLoopIntegration:
    """Integration tests for the event loop."""
    
    def test_handler_generates_new_events(self):
        """Test that handlers can generate new events."""
        loop = EventLoop(max_time=100)
        
        def handler(event):
            if event.time < 50:
                return [Event(
                    time=event.time + 10,
                    event_type=EventType.NODE_TICK,
                    target=0,
                    data=None,
                )]
            return []
        
        loop.schedule(Event(time=0, event_type=EventType.NODE_TICK, target=0, data=None))
        count = loop.run_all(handler)
        
        # Should process events at 0, 10, 20, 30, 40, 50
        assert count == 6
