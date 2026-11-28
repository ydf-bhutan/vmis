FROM clamav/clamav:1.4
RUN sed -i -E '/^[[:space:]]*(StreamMaxLength|MaxFileSize|MaxScanSize|AlertExceedsMax|AlertEncrypted)[[:space:]]/d' /etc/clamav/clamd.conf \
    && printf '\nStreamMaxLength 25M\nMaxFileSize 25M\nMaxScanSize 100M\nAlertExceedsMax yes\nAlertEncrypted yes\n' >> /etc/clamav/clamd.conf
