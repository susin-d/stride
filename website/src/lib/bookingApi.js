import { apiRequest } from './request'

export function listBookingLinks() {
  return apiRequest('/booking-links', { errorMessage: 'Could not load booking links.' })
}

export function createBookingLink(payload) {
  return apiRequest('/booking-links', {
    method: 'POST',
    body: JSON.stringify(payload),
    invalidate: ['/booking-links'],
  })
}

export function updateBookingLink(linkId, payload) {
  return apiRequest(`/booking-links/${encodeURIComponent(linkId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
    invalidate: ['/booking-links'],
  })
}

export function deleteBookingLink(linkId) {
  return apiRequest(`/booking-links/${encodeURIComponent(linkId)}`, {
    method: 'DELETE',
    invalidate: ['/booking-links'],
  })
}

export function loadPublicBooking(slug) {
  return apiRequest(`/public/booking/${encodeURIComponent(slug)}`, { auth: false })
}

export function loadPublicBookingSlots(slug, dateStr) {
  return apiRequest(
    `/public/booking/${encodeURIComponent(slug)}/slots?date=${encodeURIComponent(dateStr)}`,
    { auth: false, useCache: false },
  )
}

export function submitPublicBooking(slug, payload) {
  return apiRequest(`/public/booking/${encodeURIComponent(slug)}/book`, {
    auth: false,
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
