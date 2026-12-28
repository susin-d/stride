import { apiRequest } from './request'

function messagePath(chatId, messageId) {
  return `/whatsapp/chats/${encodeURIComponent(chatId)}/messages/${encodeURIComponent(messageId)}`
}

export function startWhatsAppChat(phoneNumber) {
  return apiRequest('/whatsapp/chats/start', {
    method: 'POST',
    body: JSON.stringify({ phone_number: phoneNumber }),
    errorMessage: 'Could not check or start WhatsApp chat.',
  })
}

export function editWhatsAppMessage(chatId, messageId, content) {
  return apiRequest(messagePath(chatId, messageId), {
    method: 'PATCH',
    body: JSON.stringify({ content }),
    errorMessage: 'Could not edit WhatsApp message.',
  })
}

export function forwardWhatsAppMessage(chatId, messageId, targetChatId) {
  return apiRequest(`${messagePath(chatId, messageId)}/forward`, {
    method: 'POST',
    body: JSON.stringify({ target_chat_id: targetChatId }),
    errorMessage: 'Could not forward WhatsApp message.',
  })
}

export function sendWhatsAppPoll({ chatId, question, options, selectableCount = 1 }) {
  return apiRequest('/whatsapp/send/poll', {
    method: 'POST',
    body: JSON.stringify({
      chat_id: chatId,
      question,
      options,
      selectable_count: selectableCount,
    }),
    errorMessage: 'Could not send poll.',
  })
}

export function sendWhatsAppLocation({ chatId, latitude, longitude, name = '', address = '' }) {
  return apiRequest('/whatsapp/send/location', {
    method: 'POST',
    body: JSON.stringify({ chat_id: chatId, latitude, longitude, name, address }),
    errorMessage: 'Could not send location.',
  })
}

export function sendWhatsAppContact({ chatId, displayName, phoneNumber }) {
  return apiRequest('/whatsapp/send/contact', {
    method: 'POST',
    body: JSON.stringify({ chat_id: chatId, display_name: displayName, phone_number: phoneNumber }),
    errorMessage: 'Could not send contact card.',
  })
}

export function sendWhatsAppSticker({ chatId, dataUri, mimeType = 'image/webp' }) {
  return apiRequest('/whatsapp/send/sticker', {
    method: 'POST',
    body: JSON.stringify({ chat_id: chatId, data_uri: dataUri, mime_type: mimeType }),
    errorMessage: 'Could not send sticker.',
  })
}

export function createWhatsAppGroup(name, participants = []) {
  return apiRequest('/whatsapp/groups', {
    method: 'POST',
    body: JSON.stringify({ name, participants }),
    errorMessage: 'Could not create group.',
  })
}

export function updateWhatsAppGroupName(groupId, name) {
  return apiRequest(`/whatsapp/groups/${encodeURIComponent(groupId)}/name`, {
    method: 'PATCH',
    body: JSON.stringify({ name }),
    errorMessage: 'Could not update group name.',
  })
}

export function updateWhatsAppGroupTopic(groupId, topic) {
  return apiRequest(`/whatsapp/groups/${encodeURIComponent(groupId)}/topic`, {
    method: 'PATCH',
    body: JSON.stringify({ topic }),
    errorMessage: 'Could not update group description.',
  })
}

export function updateWhatsAppGroupPhoto(groupId, dataUri) {
  return apiRequest(`/whatsapp/groups/${encodeURIComponent(groupId)}/photo`, {
    method: 'PUT',
    body: JSON.stringify({ data_uri: dataUri }),
    errorMessage: 'Could not update group photo.',
  })
}

export function updateWhatsAppGroupParticipants(groupId, participants, action) {
  return apiRequest(`/whatsapp/groups/${encodeURIComponent(groupId)}/participants`, {
    method: 'POST',
    body: JSON.stringify({ participants, action }),
    errorMessage: 'Could not update group participants.',
  })
}

export function setWhatsAppDisappearing(chatId, timerSeconds) {
  return apiRequest(`/whatsapp/chats/${encodeURIComponent(chatId)}/disappearing`, {
    method: 'POST',
    body: JSON.stringify({ timer_seconds: timerSeconds }),
    errorMessage: 'Could not update disappearing messages timer.',
  })
}

export function fetchWhatsAppBlocklist() {
  return apiRequest('/whatsapp/blocklist', {
    method: 'GET',
    useCache: false,
    errorMessage: 'Could not load blocked contacts.',
  })
}

export function updateWhatsAppBlocklist(chatId, action) {
  return apiRequest('/whatsapp/blocklist', {
    method: 'POST',
    body: JSON.stringify({ chat_id: chatId, action }),
    errorMessage: 'Could not update blocklist.',
  })
}

export function fetchWhatsAppPrivacy() {
  return apiRequest('/whatsapp/privacy', {
    method: 'GET',
    useCache: false,
    errorMessage: 'Could not load WhatsApp privacy settings.',
  })
}

export function updateWhatsAppPrivacy(setting, value) {
  return apiRequest('/whatsapp/privacy', {
    method: 'PUT',
    body: JSON.stringify({ setting, value }),
    errorMessage: 'Could not update WhatsApp privacy setting.',
  })
}

export function fetchWhatsAppNewsletters() {
  return apiRequest('/whatsapp/newsletters', {
    method: 'GET',
    useCache: false,
    errorMessage: 'Could not load WhatsApp Channels.',
  })
}

export function fetchCommunitySubgroups(communityId) {
  return apiRequest(`/whatsapp/communities/${encodeURIComponent(communityId)}/subgroups`, {
    method: 'GET',
    useCache: false,
    errorMessage: 'Could not load community subgroups.',
  })
}

export function linkGroupToCommunity(communityId, groupId) {
  return apiRequest('/whatsapp/communities/link', {
    method: 'POST',
    body: JSON.stringify({ community_id: communityId, group_id: groupId }),
    errorMessage: 'Could not link group to community.',
  })
}
