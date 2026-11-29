import { useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { categoryColor } from '../../lib/category'
import { formatKm } from '../../lib/format'
import { useUser } from './UserContext'

// Centre of Sarajevo, used when the offer has no location or geolocation is refused.
const SARAJEVO: [number, number] = [43.8563, 18.4131]

export default function MapView() {
  const { coords } = useUser()
  const navigate = useNavigate()
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const layerRef = useRef<L.LayerGroup | null>(null)

  const offers = useQuery({ queryKey: ['offers', coords], queryFn: () => userApi.listOffers(coords) })

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return
    const center: [number, number] = coords ? [coords.lat, coords.lng] : SARAJEVO
    const map = L.map(containerRef.current).setView(center, 14)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)
    layerRef.current = L.layerGroup().addTo(map)
    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
      layerRef.current = null
    }
  }, [coords])

  useEffect(() => {
    const layer = layerRef.current
    if (!layer || !offers.data) return
    layer.clearLayers()
    for (const item of offers.data) {
      const icon = L.divIcon({
        className: '',
        html: `<div style="background:${categoryColor(item.store.category)};color:#fff;padding:2px 6px;border-radius:9999px;font-weight:700;font-size:12px;white-space:nowrap">${formatKm(item.offer.price)}</div>`,
      })
      L.marker([item.store.lat, item.store.lng], { icon })
        .addTo(layer)
        .on('click', () => navigate(`/ponuda/${item.offer.id}`))
    }
  }, [offers.data, navigate])

  return (
    <div className="space-y-3">
      <h1 className="text-xl font-semibold">{bs.user.map.title}</h1>
      <p className="text-sm text-neutral-500">{bs.user.map.hint}</p>
      <div
        ref={containerRef}
        className="h-[60vh] w-full overflow-hidden rounded-xl ring-1 ring-neutral-200"
      />
    </div>
  )
}
