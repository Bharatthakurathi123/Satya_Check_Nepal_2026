# Pure data used across the phishing pipeline — no logic lives here.

# The 30 features the classifier was trained on (kaggle phishing dataset
# column order matters: the model expects exactly these names).
FEATURE_COLUMNS = [
    'UsingIP',
    'LongURL',
    'ShortURL',
    'Symbol@',
    'Redirecting//',
    'PrefixSuffix-',
    'SubDomains',
    'HTTPS',
    'DomainRegLen',
    'Favicon',
    'NonStdPort',
    'HTTPSDomainURL',
    'RequestURL',
    'AnchorURL',
    'LinksInScriptTags',
    'ServerFormHandler',
    'InfoEmail',
    'AbnormalURL',
    'WebsiteForwarding',
    'StatusBarCust',
    'DisableRightClick',
    'UsingPopupWindow',
    'IframeRedirection',
    'AgeofDomain',
    'DNSRecording',
    'WebsiteTraffic',
    'PageRank',
    'GoogleIndex',
    'LinksPointingToPage',
    'StatsReport',
]

MODEL_LABEL_MAP = {
    'best_model': 'Random Forest',
    'random_forest': 'Random Forest',
    'logistic_regression': 'Logistic Regression',
    'svc': 'SVM',
    'decision_tree': 'Decision Tree',
    'knn': 'KNN',
    'gradient_boosting': 'Gradient Boosting',
}

# Exact registered domains of known URL shorteners (never substring-matched).
SHORTENER_DOMAINS = {
    'bit.ly',
    'tinyurl.com',
    'goo.gl',
    't.co',
    'ow.ly',
    'is.gd',
    'buff.ly',
    'rebrand.ly',
}

# TLDs with disproportionate abuse rates in phishing feeds.
SUSPICIOUS_TLDS = {'xyz', 'tk', 'ml', 'ga', 'cf', 'gq', 'top', 'club', 'online', 'click', 'work', 'quest'}

# Credential-bait words anywhere in the path/query/subdomain.
URL_KEYWORDS = {'login', 'verify', 'confirm', 'update', 'secure', 'account', 'banking', 'signin', 'wallet', 'support'}

# Words that imitate an official portal when used as a subdomain label.
SUBDOMAIN_SOCIAL_ENGINEERING_KEYWORDS = {
    'account',
    'accounts',
    'admin',
    'billing',
    'help',
    'login',
    'secure',
    'security',
    'service',
    'signin',
    'support',
    'team',
    'verify',
    'wallet',
}

# Pressure language typical of credential-harvesting pages.
URGENCY_PATTERNS = (
    'account has been suspended',
    'verify immediately',
    'limited access',
    'unusual activity',
    'confirm your identity',
    'your account will be closed',
    'security alert',
    'act now',
    'expires in',
)

# Form-field descriptors that indicate sensitive data capture.
SENSITIVE_FIELD_PATTERNS = (
    'password',
    'passwd',
    'credit',
    'card',
    'ccnum',
    'cvv',
    'cvc',
    'ssn',
    'otp',
    '2fa',
    'pin',
    'security_code',
    'seed',
    'recovery',
    'private_key',
    'mnemonic',
)

# Brands commonly impersonated, mapped to their legitimate registered domains.
KNOWN_BRANDS = {
    'paypal': {'paypal.com'},
    'google': {'google.com', 'accounts.google.com'},
    'amazon': {'amazon.com'},
    'apple': {'apple.com', 'icloud.com'},
    'microsoft': {'microsoft.com', 'live.com', 'office.com', 'outlook.com'},
    'facebook': {'facebook.com', 'meta.com'},
    'instagram': {'instagram.com'},
    'netflix': {'netflix.com'},
    'coinbase': {'coinbase.com'},
    'binance': {'binance.com'},
    'github': {'github.com'},
    'dropbox': {'dropbox.com'},
    'chase': {'chase.com'},
    'bank of america': {'bankofamerica.com'},
    'wells fargo': {'wellsfargo.com'},
    # Nepali digital-payment wallets & gateways (frequent phishing targets).
    'connectips': {'connectips.com'},
    'esewa': {'esewa.com.np'},
    'khalti': {'khalti.com'},
    'fonepay': {'fonepay.com'},
    'ime pay': {'imepay.com.np'},
    'prabhupay': {'prabhupay.com'},
    # Major Nepali banks.
    'nabil bank': {'nabilbank.com'},
    'nic asia': {'nicasiabank.com'},
    'global ime': {'globalimebank.com'},
    'kumari bank': {'kumaribank.com'},
    'siddhartha bank': {'siddharthabank.com'},
}

# Domains that short-circuit the pipeline to SAFE on an exact host match.
CANONICAL_TRUSTED_DOMAINS = {
    domain
    for legitimate_domains in KNOWN_BRANDS.values()
    for domain in legitimate_domains
} | {
    'adobe.com',
    'airbnb.com',
    'aliexpress.com',
    'baidu.com',
    'bbc.com',
    'cnn.com',
    'ebay.com',
    'linkedin.com',
    'nytimes.com',
    'reddit.com',
    'salesforce.com',
    'spotify.com',
    'tiktok.com',
    'twitter.com',
    'wikipedia.org',
    'x.com',
    'yahoo.com',
    'youtube.com',
}

# CAs that hand out free short-lived certificates (informational only).
FREE_CA_NAMES = ("let's encrypt", 'zerossl', 'google trust services')

# Ubiquitous, legitimate embed/analytics hosts whose (often hidden) iframes
# appear on most real websites and must not count as phishing iframes.
BENIGN_EMBED_DOMAINS = {
    'googletagmanager.com',
    'google.com',
    'gstatic.com',
    'doubleclick.net',
    'youtube.com',
    'youtube-nocookie.com',
    'vimeo.com',
    'facebook.com',
    'facebook.net',
    'twitter.com',
    'x.com',
    'instagram.com',
    'recaptcha.net',
    'hcaptcha.com',
    'spotify.com',
    'soundcloud.com',
}

# Free app/page hosting platforms frequently abused for phishing deployments.
FREE_HOST_SUFFIXES = (
    'vercel.app',
    'netlify.app',
    'github.io',
    'pages.dev',
    'web.app',
    'firebaseapp.com',
    'appspot.com',
    'railway.app',
    'fly.dev',
    'herokuapp.com',
)
