import { expect, test } from '@playwright/test'

test('live call supports GPS denial, GPS permission and session radius changes', async ({ page, context }) => {
  test.skip(!process.env.PLAYWRIGHT_BASE_URL, 'Requires the running Compose API and Redis')
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({latitude:12.9876, longitude:80.2225, accuracy:24})
  await page.addInitScript(() => {
    const original = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation)
    let requests = 0
    navigator.geolocation.getCurrentPosition = (success, error, options) => {
      if (++requests === 1) error?.({code:1} as GeolocationPositionError)
      else original(success, error, options)
    }
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {value: async () => {
      throw new DOMException('Denied in this test', 'NotAllowedError')
    }})
  })
  await page.goto('/')
  await page.getByRole('link', {name:'Start a Call'}).click()
  await page.getByLabel('Manual location').fill('Velachery')
  await page.getByRole('button', {name:'Look up place'}).click()
  await page.getByRole('button', {name:'Use name without map match'}).click()
  await expect(page.getByText('Velachery', {exact:true})).toBeVisible()
  const use = page.getByRole('button', {name:'Use my location'})
  await use.click()
  await expect(page.getByText(/Browser location could not be accessed/)).toBeVisible()
  const posted = page.waitForRequest(request => request.method() === 'POST' && request.url().endsWith('/location'))
  await use.click()
  expect((await posted).postDataJSON().coordinates).toEqual({latitude:12.99, longitude:80.22})
  await expect(page.getByText('Approximate browser location', {exact:true})).toBeVisible()
  await page.getByLabel('Search radius').selectOption('10')
  await expect(page.getByLabel('Search radius')).toHaveValue('10')
  await expect(page.getByText('Approximate browser location', {exact:true})).toBeVisible()
  await page.getByRole('button', {name:'End call'}).click()
  await expect(page.getByRole('heading', {name:'Thanks for talking with Vaani.'})).toBeVisible()
  await page.getByRole('link', {name:'Return to home'}).click()
  await expect(page).toHaveURL(/#home$/)
})
