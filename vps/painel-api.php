<?php
// Repassa https://grupo.conferidos.com/painel-api/?p=/rota para a API local (127.0.0.1:8787).
// O token é conferido pela própria API; aqui só repassamos o cabeçalho Authorization.
$p = isset($_GET['p']) ? $_GET['p'] : '/ping';
if (!preg_match('#^/[a-z\-]+$#', $p)) { http_response_code(400); exit('{"erro":"rota"}'); }
$q = $_GET; unset($q['p']);
$url = 'http://127.0.0.1:8787' . $p . ($q ? '?' . http_build_query($q) : '');
$auth = isset($_SERVER['HTTP_AUTHORIZATION']) ? $_SERVER['HTTP_AUTHORIZATION'] : '';
if (!$auth && function_exists('getallheaders')) {
  foreach (getallheaders() as $k => $v) { if (strtolower($k) === 'authorization') $auth = $v; }
}
$ch = curl_init($url);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_TIMEOUT, 60);
curl_setopt($ch, CURLOPT_HTTPHEADER, ['Authorization: ' . $auth, 'Content-Type: application/json']);
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
  curl_setopt($ch, CURLOPT_POST, true);
  curl_setopt($ch, CURLOPT_POSTFIELDS, file_get_contents('php://input'));
}
$body = curl_exec($ch);
$code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
curl_close($ch);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex');
http_response_code($code ?: 502);
echo $body === false ? '{"erro":"api fora"}' : $body;
