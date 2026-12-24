package webhook

import (
	"log"
	"runtime/debug"
	"sync"
)

// maxWaiting limits the memory used per user while the backend is down.
const maxWaiting = 1000

type queued struct {
	// body may only be read once ready is closed; it is nil when there is nothing to deliver.
	body  []byte
	ready chan struct{}
	// done is closed when the event was delivered or given up.
	done chan struct{}
}

// userQueues delivers each user's events one by one, and different users at the same time.
type userQueues struct {
	lock    sync.Mutex
	waiting map[string][]*queued
	deliver func(userID string, body []byte)
}

var events = &userQueues{waiting: make(map[string][]*queued), deliver: deliver}

// add reserves the event's place in the queue at once and calls build in the background, so events
// that take long to build are prepared side by side and still arrive in order.
func (q *userQueues) add(userID string, build func() []byte) <-chan struct{} {
	event := &queued{ready: make(chan struct{}), done: make(chan struct{})}
	q.lock.Lock()
	defer q.lock.Unlock()
	queue, running := q.waiting[userID]
	if len(queue) >= maxWaiting {
		log.Printf("[User %s] Webhook event lost: %d are already waiting", userID, len(queue))
		close(event.done)
		return event.done
	}
	q.waiting[userID] = append(queue, event)
	go func() {
		defer close(event.ready)
		// One message that cannot be handled must not end the connections of all users.
		defer func() {
			if err := recover(); err != nil {
				log.Printf("[User %s] Webhook event lost, building it panicked: %v\n%s", userID, err, debug.Stack())
			}
		}()
		event.body = build()
	}()
	if !running {
		go q.run(userID)
	}
	return event.done
}

// busyUsers counts the users with an event waiting or on its way.
func (q *userQueues) busyUsers() int {
	q.lock.Lock()
	defer q.lock.Unlock()
	return len(q.waiting)
}

// run exists only while the user has events waiting.
func (q *userQueues) run(userID string) {
	for {
		q.lock.Lock()
		queue := q.waiting[userID]
		if len(queue) == 0 {
			delete(q.waiting, userID)
			q.lock.Unlock()
			return
		}
		event := queue[0]
		queue[0] = nil
		q.waiting[userID] = queue[1:]
		q.lock.Unlock()
		<-event.ready
		if event.body != nil {
			q.deliver(userID, event.body)
		}
		close(event.done)
	}
}
