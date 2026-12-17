'use strict'
// Keep the sealed simulator in its own document. Enter scenes only via its UI.
const frame = document.querySelector('iframe')
const notice = document.querySelector('#notice')
const expand = document.querySelector('#expand')
const view = new URLSearchParams(location.search).get('view')
const worlds = ['Saturn', 'Earth', 'Moon', 'Mars', 'Jupiter']
const world = worlds.find(name => name.toLowerCase() === view)
const scenes = new Map([
  ['disk', ['Demos → Black hole', ['#demos', '#openDisk']]],
  ['atlas', ['Demos → Particle Atlas → 3D membranes', ['#demos', '#openAtlas']]],
  ['artemis', ['Missions → Artemis II', ['#missions']]],
  ['pipeline', ['Pipeline or F2', ['#inspect']]]
])
const [hint, controls] = scenes.get(view) || [world && world !== 'Saturn' ? 'Select ' + world : '', []]
const back = document.querySelector('#back')
if (scenes.has(view)) back.hash = view === 'pipeline' ? 'pipeline' : 'scenes'
const localPages = ['./', 'index.html'].map(path => new URL(path, location.href).href)
if (localPages.includes(document.referrer)) {
  back.onclick = event => {
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey && history.length > 1) {
      event.preventDefault()
      history.back()
    }
  }
}

if (document.fullscreenEnabled && frame.requestFullscreen) {
  expand.hidden = false
  expand.onclick = () => frame.requestFullscreen().then(() => frame.focus())
    .catch(() => { notice.textContent = 'Full screen unavailable. Try Standalone.' })
}

frame.onload = () => {
  if (!frame.hasAttribute('src')) return
  if (frame.contentDocument?.URL === 'about:blank') return
  notice.textContent = ''
  // Some browsers isolate file:// documents, even in the same folder.
  const doc = frame.contentDocument
  if (!doc) {
    notice.textContent = hint
    frame.focus()
    return
  }
  if (doc.body.dataset.ready !== 'yes') {
    notice.textContent = 'Check WebGL 2 and floating-point buffer support.'
    return
  }
  const find = (selector, text) => Array.from(doc.querySelectorAll(selector))
    .find(button => button.textContent.trim().startsWith(text))
  try {
    for (const selector of controls) doc.querySelector(selector).click()
    if (world && world !== 'Saturn') find('#worlds button', world).click()
    if (view === 'artemis') find('#missionList button', 'Artemis II').click()
    if (view === 'atlas') {
      const variant = doc.querySelector('#variant')
      variant.value = find('#variant option', '3D membranes').value
      variant.dispatchEvent(new frame.contentWindow.Event('change', { bubbles: true }))
    }
    if (!doc.querySelector('#fail').hidden) notice.textContent = 'Unable to initialise scene'
  } catch {
    notice.textContent = hint
  }
  frame.focus()
}
frame.src = 'simulator/index.html'
