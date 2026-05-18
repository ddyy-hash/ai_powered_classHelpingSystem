export function isHomeworkOwnedByUser(item, user) {
  const uploader = String(item?.uploader ?? '').trim()
  const userId = String(user?.id ?? '').trim()
  const username = String(user?.username ?? '').trim()

  if (!uploader) return false

  return uploader === userId || uploader === username
}
