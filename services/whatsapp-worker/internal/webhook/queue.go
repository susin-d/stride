package webhook

import (
	"log"
	"sync"
)

// maxWaiting limits the memory used per user while the backend is down.
const maxWaiting = 1000

type queued struct {
	body []byte
	// done is closed when the event was delivered or given up.
	done chan struct{}
}

// userQueues delivers each user's events one by one, and different users at the same time.
type userQueues struct {
	lock    sync.Mutex
	waiting map[string][]queued
	deliver func(userID string, body []byte)
}

var events = &userQueues{waiting: make(map[string][]queued), deliver: deliver}

func (q *userQueues) add(userID string, body []byte) <-chan struct{} {
	event := queued{body: body, done: make(chan struct{})}
	q.lock.Lock()
	defer q.lock.Unlock()
	queue, running := q.waiting[userID]
	if len(queue) >= maxWaiting {
		log.Printf("[User %s] Webhook event lost: %d are already waiting", userID, len(queue))
		close(event.done)
		return event.done
	}
	q.waiting[userID] = append(queue, event)
	if !running {
		go q.run(userID)
	}
	return event.done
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
		queue[0] = queued{}
		q.waiting[userID] = queue[1:]
		q.lock.Unlock()
		q.deliver(userID, event.body)
		close(event.done)
	}
}
