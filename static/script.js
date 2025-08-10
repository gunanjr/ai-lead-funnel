document.addEventListener('click', async (e) => {
  if (e.target.matches('.gen')) {
    const id = e.target.dataset.id
    const res = await fetch(`/generate/${id}`, {method: 'POST'})
    const j = await res.json()
    document.getElementById('preview').innerText = j.message
  }
  if (e.target.matches('.send')) {
    const id = e.target.dataset.id
    const res = await fetch(`/send/${id}`, {method:'POST'})
    const j = await res.json()
    if (j.ok) {
      document.getElementById('booking').innerHTML = 'Booking link (mock): ' + j.booking_link
      alert('Sent! Booking link: ' + j.booking_link)
      window.location.reload()
    } else {
      alert('Send error: ' + (j.error || JSON.stringify(j)))
    }
  }
  if (e.target.matches('.history')) {
    const id = e.target.dataset.id
    const res = await fetch(`/lead_history/${id}`)
    const j = await res.json()
    const container = document.getElementById('historyContent')
    if (j.ok) {
      container.innerHTML = ''
      if (j.history.length === 0) container.innerHTML = '<p>No messages yet</p>'
      j.history.forEach(m => {
        const el = document.createElement('div')
        el.style.borderBottom = '1px solid #eee'
        el.style.padding = '6px 0'
        el.innerHTML = `<strong>${m.channel}</strong> — ${m.sent_at || 'draft'} <br> ${m.content} <br> Opened: ${m.opened} Clicked: ${m.clicked}`
        container.appendChild(el)
      })
      document.getElementById('historyModal').style.display = 'block'
    } else {
      alert('Could not load history')
    }
  }
  if (e.target.matches('#enqueue')) {
    const res = await fetch('/enqueue_followups', {method:'POST'})
    const j = await res.json()
    alert('Enqueued: ' + j.enqueued)
  }
})
