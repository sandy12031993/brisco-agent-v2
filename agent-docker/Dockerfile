FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
ARG TZ=Asia/Kolkata
ENV TZ=${TZ}
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

# --- Base tools (+ tzdata) ----------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
    software-properties-common \
    ca-certificates \
    gnupg2 \
    curl wget git nano vim unzip zip make \
    build-essential \
    python3 python3-pip python3-venv \
    openssl \
    tzdata \
 && rm -rf /var/lib/apt/lists/*

# Configure system timezone before any PHP/Composer usage
RUN ln -fs /usr/share/zoneinfo/${TZ} /etc/localtime \
 && echo "${TZ}" > /etc/timezone \
 && dpkg-reconfigure -f noninteractive tzdata

# --- PHP 7.4 + 8.1 ------------------------------------------------------------
RUN add-apt-repository ppa:ondrej/php -y && apt-get update && apt-get install -y --no-install-recommends \
    php7.4 php7.4-cli php7.4-common php7.4-mbstring php7.4-xml php7.4-curl php7.4-zip \
    php8.1 php8.1-cli php8.1-common php8.1-mbstring php8.1-xml php8.1-curl php8.1-zip \
 && rm -rf /var/lib/apt/lists/*

# Make PHP 8.1 the default "php"
RUN update-alternatives --install /usr/bin/php php /usr/bin/php8.1 81 \
 && update-alternatives --install /usr/bin/php php /usr/bin/php7.4 74 \
 && php -v

# Set PHP CLI timezones explicitly for both versions (defuses Composer fatal)
RUN printf "date.timezone=%s\n" "${TZ}" | tee /etc/php/8.1/cli/conf.d/99-timezone.ini >/dev/null \
 && printf "date.timezone=%s\n" "${TZ}" | tee /etc/php/7.4/cli/conf.d/99-timezone.ini >/dev/null

# --- Composer (latest) --------------------------------------------------------
ENV COMPOSER_ALLOW_SUPERUSER=1
RUN curl -fsSL https://getcomposer.org/installer -o /tmp/composer-setup.php \
 && php /tmp/composer-setup.php --install-dir=/usr/local/bin --filename=composer \
 && php -d date.timezone=${TZ} /usr/local/bin/composer --version

# --- NVM + Node 14/18/20 -----------------------------------------------------
ENV NVM_DIR=/usr/local/nvm
RUN mkdir -p $NVM_DIR
# Install NVM
RUN curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
# Install Node versions & set 20 as default
RUN bash -lc ". $NVM_DIR/nvm.sh \
    && nvm install 14 \
    && nvm install 18 \
    && nvm install 20 \
    && nvm alias default 20 \
    && nvm use default \
    && node -v && npm -v"

# Make nvm available in all shells
RUN echo 'export NVM_DIR="/usr/local/nvm"'                        >  /etc/profile.d/nvm.sh \
 && echo '[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"'       >> /etc/profile.d/nvm.sh \
 && echo '[ -s "$NVM_DIR/bash_completion" ] && . "$NVM_DIR/bash_completion"' >> /etc/profile.d/nvm.sh

# --- Global analyzers/tools ---------------------------------------------------
# PHP analyzers (install under PHP 8.1 runtime; still usable on PHP 7.4 code)
RUN composer global require \
      phpstan/phpstan:^1 \
      vimeo/psalm:^5 \
      rector/rector:^1 \
 && ln -s /root/.composer/vendor/bin/phpstan /usr/local/bin/phpstan \
 && ln -s /root/.composer/vendor/bin/psalm   /usr/local/bin/psalm \
 && ln -s /root/.composer/vendor/bin/rector  /usr/local/bin/rector

# Node analyzers (install with Node 20 by default)
RUN bash -lc ". $NVM_DIR/nvm.sh && nvm use 20 && npm i -g typescript eslint" \
 && ln -s $NVM_DIR/versions/node/$(bash -lc ". $NVM_DIR/nvm.sh && nvm which 20 | xargs dirname | xargs dirname")/bin/tsc /usr/local/bin/tsc || true \
 && ln -s $NVM_DIR/versions/node/$(bash -lc ". $NVM_DIR/nvm.sh && nvm which 20 | xargs dirname | xargs dirname")/bin/eslint /usr/local/bin/eslint || true

# --- Python virtualenv for agent tools (avoids PEP 668) ----------------------
RUN python3 -m venv /opt/agent-venv \
 && /opt/agent-venv/bin/python -m pip install --upgrade pip setuptools wheel
ENV VIRTUAL_ENV=/opt/agent-venv
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

# Install base Python packages
RUN pip install --no-cache-dir \
      requests beautifulsoup4 lxml \
      pandas tiktoken \
      openai langchain

# Copy and install Analysis Agent requirements
COPY ../analysis/requirements.txt /tmp/analysis-requirements.txt
RUN pip install --no-cache-dir -r /tmp/analysis-requirements.txt

# Copy and install Planner Agent requirements
COPY ../planner/requirements.txt /tmp/planner-requirements.txt
RUN pip install --no-cache-dir -r /tmp/planner-requirements.txt

# (Optional) convenience aliases for venv tools
RUN ln -sf /opt/agent-venv/bin/python /usr/local/bin/agent-python \
 && ln -sf /opt/agent-venv/bin/pip    /usr/local/bin/agent-pip

# --- Handy aliases & helpers --------------------------------------------------
# php74/php81 will call specific binaries.
# node14/node18/node20 will run with nvm exec so PATH/etc is correct.
RUN printf '%s\n' \
  "alias ll='ls -la --color=auto'" \
  "alias php74='/usr/bin/php7.4'" \
  "alias php81='/usr/bin/php8.1'" \
  "nodever() { . /etc/profile.d/nvm.sh >/dev/null 2>&1; nvm exec \"\$1\" node \"\$@\"; }" \
  "npmver()  { . /etc/profile.d/nvm.sh >/dev/null 2>&1; nvm exec \"\$1\" npm  \"\$@\"; }" \
  "alias node14='nodever 14'" \
  "alias node18='nodever 18'" \
  "alias node20='nodever 20'" \
  > /etc/profile.d/aliases.sh

# Ensure login/non-login shells load nvm + aliases
RUN echo '. /etc/profile.d/nvm.sh'     >> /etc/bash.bashrc \
 && echo '. /etc/profile.d/aliases.sh' >> /etc/bash.bashrc

# --- Workspace ---------------------------------------------------------------
RUN mkdir -p /agent/tools
WORKDIR /agent

CMD ["/bin/bash"]
