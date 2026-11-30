export type Business = {
  id: string
  name: string
  category?: string
  address?: string
  distance?: string
  rating?: number
  reviewCount?: number
  price?: string
  hours?: string
  phone?: string
  sources?: { label: string; url?: string }[]
  retrievedAt?: string
}
