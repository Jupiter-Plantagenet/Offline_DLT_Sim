"""
Event Loop for the Offline DLT Simulator.

The event loop is the heart of the discrete-event simulation.
It maintains a priority queue of events ordered by logical time
and dispatches them to the appropriate handlers.
"""

import heapq
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from ..core.types import Event, EventType, LogicalTime


@dataclass
class EventLoop:
    """
    Priority queue-based event loop for discrete-event simulation.
    
    Events are processed in order of their logical time. When multiple
    events have the same time, they are processed in order of event type
    (for determinism).
    
    Attributes:
        current_time: Current simulation time
        max_time: Maximum simulation time (simulation ends when reached)
    """
    max_time: LogicalTime
    current_time: LogicalTime = 0
    _queue: List[Event] = field(default_factory=list)
    _event_counter: int = 0  # For stable sorting
    
    def schedule(self, event: Event) -> None:
        """
        Schedule an event for future processing.
        
        Args:
            event: Event to schedule
            
        Raises:
            ValueError: If event time is in the past
        """
        if event.time < self.current_time:
            raise ValueError(
                f"Cannot schedule event in the past: "
                f"event time {event.time} < current time {self.current_time}"
            )
        # Use counter for stable sorting when times are equal
        heapq.heappush(self._queue, (event.time, event.event_type.value, self._event_counter, event))
        self._event_counter += 1
    
    def schedule_many(self, events: List[Event]) -> None:
        """
        Schedule multiple events.
        
        Args:
            events: List of events to schedule
        """
        for event in events:
            self.schedule(event)
    
    def pop(self) -> Optional[Event]:
        """
        Get the next event to process.
        
        Returns:
            Next event, or None if queue is empty or past max_time
        """
        if not self._queue:
            return None
        
        # Peek at next event
        time, _, _, event = self._queue[0]
        
        if time > self.max_time:
            return None
        
        # Pop and update current time
        heapq.heappop(self._queue)
        self.current_time = event.time
        return event
    
    def peek(self) -> Optional[Event]:
        """
        Peek at the next event without removing it.
        
        Returns:
            Next event, or None if queue is empty
        """
        if not self._queue:
            return None
        return self._queue[0][3]
    
    def is_empty(self) -> bool:
        """Check if the event queue is empty."""
        return len(self._queue) == 0
    
    def has_events_before(self, time: LogicalTime) -> bool:
        """Check if there are events before the given time."""
        if not self._queue:
            return False
        return self._queue[0][0] < time
    
    def clear(self) -> None:
        """Clear all pending events."""
        self._queue.clear()
        self._event_counter = 0
    
    def pending_count(self) -> int:
        """Get the number of pending events."""
        return len(self._queue)
    
    def run_until(
        self,
        time: LogicalTime,
        handler: Callable[[Event], List[Event]],
    ) -> int:
        """
        Run the event loop until the specified time.
        
        Args:
            time: Time to run until
            handler: Function that processes an event and returns new events
            
        Returns:
            Number of events processed
        """
        count = 0
        while self._queue and self._queue[0][0] <= time:
            event = self.pop()
            if event is None:
                break
            new_events = handler(event)
            self.schedule_many(new_events)
            count += 1
        return count
    
    def run_all(self, handler: Callable[[Event], List[Event]]) -> int:
        """
        Run the event loop until completion.
        
        Args:
            handler: Function that processes an event and returns new events
            
        Returns:
            Number of events processed
        """
        count = 0
        while True:
            event = self.pop()
            if event is None:
                break
            new_events = handler(event)
            self.schedule_many(new_events)
            count += 1
        return count
