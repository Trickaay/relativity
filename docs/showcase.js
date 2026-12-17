'use strict'
const byId = id => document.getElementById(id)
const worlds = ['Saturn', 'Earth', 'Moon', 'Mars', 'Jupiter']
let selected = 0
let pending

function changeWorld(step) {
  selected = (selected + step + worlds.length) % worlds.length
  const name = worlds[selected]
  const key = name.toLowerCase()
  const image = new Image()
  pending = image
  image.onload = () => {
    if (pending !== image) return
    byId('compact').srcset = 'media/' + key + '-small.webp'
    byId('planet').src = 'media/' + key + '.webp'
    byId('planet').alt = name + ' in the Relativity simulator'
    byId('world').textContent = name
    byId('number').textContent = String(worlds.indexOf(name) + 1).padStart(2, '0')
    byId('launch').href = 'play.html?view=' + key
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      byId('planet').animate([{ opacity: .55 }, { opacity: 1 }], { duration: 330 })
    }
  }
  image.src = 'media/' + key + (matchMedia('(max-width:740px)').matches ? '-small.webp' : '.webp')
}
byId('previous').onclick = () => changeWorld(-1)
byId('next').onclick = () => changeWorld(1)

const trailer = byId('trailer')
const video = trailer.querySelector('video')
byId('watch').onclick = () => {
  trailer.showModal()
  // Native playback controls remain available if the browser declines play().
  video.play().catch(() => {})
}
trailer.onclose = () => {
  video.pause()
  video.currentTime = 0
}
byId('controls').onclick = () => byId('guide').showModal()
for (const dialog of document.querySelectorAll('dialog')) {
  dialog.querySelector('button').onclick = () => dialog.close()
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return
    const r = dialog.getBoundingClientRect()
    if (event.clientX < r.left || event.clientX > r.right ||
        event.clientY < r.top || event.clientY > r.bottom) dialog.close()
  })
}

const buttons = document.querySelectorAll('[data-source]')
for (const button of buttons) {
  button.onclick = () => {
    for (const item of buttons) {
      item.setAttribute('aria-pressed', String(item === button))
      byId(item.dataset.source).hidden = item !== button
    }
    const kernel = button.dataset.source === 'kernel'
    byId('filename').textContent = kernel ? 'gravity.rfrk' : 'kick.glsl'
    byId('stage').textContent = kernel ? 'VisiLang kernel' : 'SDK output before WebGL adaptation'
  }
}
