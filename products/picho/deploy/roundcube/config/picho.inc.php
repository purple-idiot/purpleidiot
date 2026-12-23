<?php
$mailHostname = getenv('PICHO_MAIL_HOSTNAME') ?: '';
$roundcubeKey = getenv('ROUNDCUBEMAIL_DES_KEY') ?: '';
$config['product_name'] = 'Picho Webmail';
$config['support_url'] = '';
$config['enable_installer'] = false;
$config['default_host'] = 'ssl://dovecot';
$config['default_port'] = 993;
$config['smtp_server'] = 'tls://postfix';
$config['smtp_port'] = 587;
$config['smtp_user'] = '%u';
$config['smtp_pass'] = '%p';
$config['smtp_auth_type'] = 'LOGIN';
$config['force_https'] = true;
$config['session_secure'] = true;
$config['session_samesite'] = 'Lax';
$config['des_key'] = $roundcubeKey;
$config['plugins'] = ['archive', 'zipdownload'];
$verifiedTlsOptions = [
    'verify_peer' => true,
    'verify_peer_name' => true,
    'allow_self_signed' => false,
    'peer_name' => $mailHostname,
    'SNI_enabled' => true,
];
$config['imap_conn_options'] = ['ssl' => $verifiedTlsOptions];
$config['smtp_conn_options'] = ['ssl' => $verifiedTlsOptions];
