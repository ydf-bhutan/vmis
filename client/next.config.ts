import type { NextConfig } from "next"

const nextConfig: NextConfig = {
  allowedDevOrigins: ["127.0.0.1"],
  async redirects() {
    return [
      { source: "/join", destination: "/register", permanent: false },
      {
        source: "/apply/cluster-coordinator",
        destination: "/register/cluster-coordinator",
        permanent: true,
      },
      {
        source: "/apply/dzongkhag-coordinator",
        destination: "/register/dzongkhag-coordinator",
        permanent: true,
      },
    ]
  },
}

export default nextConfig
