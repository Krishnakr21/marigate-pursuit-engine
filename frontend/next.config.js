/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // The app does not use next/image. This turns off its public /_next/image endpoint.
  images: { unoptimized: true },
}

module.exports = nextConfig
