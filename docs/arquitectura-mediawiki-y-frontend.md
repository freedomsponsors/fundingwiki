# Arquitectura de FundingWiki y MediaWiki

## Decisión principal: MediaWiki gestiona las sesiones de usuario

La identidad de los usuarios pertenece a MediaWiki. Así podemos permitir que una persona participe en FundingWiki sin registrarse: MediaWiki puede asignarle una cuenta temporal, una función integrada en la plataforma. Si más adelante se registra, MediaWiki sigue siendo quien gestiona su cuenta y su sesión.

Django conserva un perfil local asociado a la identidad de MediaWiki porque FundingWiki necesita usuarios en sus propios modelos (por ejemplo, para crear issues y registrar votos). Ese perfil es una correspondencia para la aplicación: no sustituye la contraseña ni la sesión de MediaWiki. El middleware consulta a MediaWiki quién es el usuario y mantiene esa correspondencia en `MWIdentity` y `User`.

### Cómo funcionan las cookies

Después de iniciar sesión o de crear una cuenta temporal, MediaWiki entrega cookies al navegador. En esta instalación el prefijo es `mediawiki`, la ruta es `/`, la cookie está marcada como `Secure` y usa `SameSite=Lax`. Al ser `funding.wiki` el mismo origen para la aplicación y las rutas públicas de MediaWiki, el navegador adjunta automáticamente las cookies a las peticiones correspondientes; el código no necesita leer el valor de la cookie de sesión para que el navegador la envíe.

Cuando una petición llega a Django, `MediaWikiIdentityMiddleware` recoge solo las cookies cuyo nombre empieza por el prefijo configurado. Si encuentra la cookie de sesión, consulta `http://mediawiki/api.php` dentro de la red Docker, enviando esas cookies y el `Host` público `funding.wiki`. MediaWiki valida la sesión y devuelve la identidad. Django no confía en una sesión de Django como sustituto de la sesión de MediaWiki. Tampoco reenvía cookies ajenas a MediaWiki, como `user_identify`.

La respuesta de identidad se guarda en caché durante 20 segundos para reducir consultas repetidas. La cookie `csrftoken` de Django es independiente: protege las peticiones de escritura a Django, pero no identifica al usuario ante MediaWiki.

Cuando una operación necesita una identidad temporal y todavía no existe, el frontend usa el flujo de cuentas temporales de MediaWiki: comprueba `userinfo`, solicita un nombre temporal, obtiene la página principal y un token CSRF de MediaWiki y realiza una edición sin cambios para completar la creación y vinculación de la cuenta en el navegador. Después verifica la identidad con `userinfo`. Este flujo se inicia cuando una operación de escritura de la aplicación recibe el `401` que indica que falta la identidad.

## Qué gestiona cada aplicación

MediaWiki es el sistema de documentación: páginas wiki, historial de revisiones, comparación de cambios (diff), permisos y subida y reutilización de imágenes. La documentación conserva las herramientas propias de MediaWiki y no necesita duplicarse en las tablas de Django.

Django/Vue gestiona la experiencia de FundingWiki: issues, propuestas, búsqueda, votos, formularios y las vistas de la aplicación. Cuando se guarda un issue público que cumple las condiciones definidas, Django comprueba que no exista ya una página con ese título y crea una página en MediaWiki mediante su API interna. Guarda los identificadores de página y revisión para enlazar ambos registros. La cookie de MediaWiki del navegador se reenvía a MediaWiki para autorizar la edición.

## Extensión `LayoutExport`

`LayoutExport` es la extensión que permite que la interfaz Vue reproduzca partes del marco de MediaWiki/Vector. Añade `action=layout` a la API de MediaWiki. La respuesta JSON puede incluir datos de usuario, herramientas personales, sidebar, footer, logotipo e información del sitio. La extensión construye esos datos usando el skin Vector 2022 activo, normaliza los enlaces a campos simples para Vue y marca la respuesta como privada porque depende de la sesión del usuario. Omite las secciones del sidebar que dependen de la página wiki concreta, como búsqueda, herramientas y lenguas.

Vue pide `action=layout` y construye el encabezado, menú lateral, enlaces de cuenta y pie de página usando las clases de Vector. La extensión también declara el módulo ResourceLoader `ext.LayoutExport.codex.styles`. Ese módulo usa `CodexModule` y limita sus estilos a los componentes Codex declarados; es solo CSS, no descarga el JavaScript de esos componentes.

El CSS de Vector y ese módulo de estilos se solicitan desde `/w/load.php`. En el frontend actual esa petición se añade después del primer pintado de la aplicación para que no retrase la primera presentación de la portada.

## Extensión `FundingWikiIssues`

La otra extensión instalada, `FundingWikiIssues`, sincroniza cambios hechos en las páginas wiki que representan issues. Escucha los hooks de MediaWiki `PageSaveComplete` y `PageMoveComplete`. Después envía a Django el identificador de página y revisión, el tipo de operación y el título nuevo (y el anterior al mover una página).

La notificación se firma con HMAC-SHA256 usando `MEDIAWIKI_SYNC_SECRET`. Django compara la firma en `/integrations/mediawiki/issue-event`; si es válida, consulta MediaWiki por la red interna y actualiza el título, descripción y revisión guardados en el issue. También invalida y vuelve a generar el índice de búsqueda cuando corresponde. La URL Docker predeterminada de la notificación es `http://app:8000/integrations/mediawiki/issue-event`.

La extensión intenta entregar el evento hasta tres veces con un timeout por petición. Además, el comando Django `sync_mediawiki_issues` recorre `RecentChanges` para recuperar cambios asociados si una notificación no llegó. Como mejora futura se puede debatir una cola/outbox durable para que un fallo temporal no dependa de reintentos síncronos durante el guardado de una página. La comunicación entre MediaWiki y Django debe mantenerse dentro de la red Docker y autenticada con la firma compartida.

Esta extensión ya sigue el patrón servidor-servidor: MediaWiki notifica a Django por la red Docker. La propuesta de pasar las llamadas autenticadas del navegador por Django complementaría ese flujo en la otra dirección: Django actuaría como punto de integración con MediaWiki, usando la API interna y las cookies verificadas. No sustituiría los hooks de la extensión, que son los que avisan de ediciones y movimientos.

## Codex, Vuetify y Element Plus

Codex es la biblioteca de componentes Vue que utiliza MediaWiki. Sus componentes siguen los patrones visuales y de accesibilidad de Wikimedia; el módulo ResourceLoader puede servir los estilos de los componentes concretos que se necesitan.

En FundingWiki también están instalados Vuetify y Element Plus. Vuetify aporta componentes de formularios, botones, diálogos y alertas; Element Plus se usa para la selección de etiquetas. Mantener varias bibliotecas puede ser práctico mientras el equipo conoce mejor Vuetify y Element Plus, pero implica estilos y componentes duplicados y más dependencias que cargar y mantener. Codex ofrece mayor coherencia con Vector, pero una migración total tiene un coste de aprendizaje y reimplementación para el equipo.

La integración inicial cargaba Codex junto con Vuetify, Element Plus y los estilos de Vector. La captura de red mostró los recursos principales de Vue sin compresión: aproximadamente 486 KB de JavaScript y 131 KB de CSS transferidos casi completos. Codex no era la única causa; también contribuían las bibliotecas coexistentes, los estilos y la forma de entrega de los archivos. Se retiró `CdxTypeaheadSearch`, que no era necesaria para FundingWiki, y el build genera ahora variantes gzip de los archivos estáticos. En la compilación actual el JavaScript principal mide unos 439 KB sin comprimir y 150 KB comprimido; el CSS principal, 131 KB y 18,7 KB respectivamente.

Para mostrar la portada antes de cargar el resto, el HTML contiene una estructura inicial ligera y estilos críticos propios. La caja “What's on your mind?” es un `textarea` nativo: aparece y permite escribir sin esperar a JavaScript ni a Vuetify. Al montar la aplicación se conserva el texto escrito; la lógica de envío solo lee el valor cuando se pulsa el botón. El sidebar empieza plegado. Después se monta la aplicación, se carga el CSS de Vector/Codex y el resto de datos de MediaWiki se solicita de forma independiente.

En el código actual no hay componentes Vue de Codex importados por las pantallas; el módulo de estilos Codex/Vector continúa cargándose después del primer pintado. La dependencia npm se conserva. Las flechas de voto son SVG inline, por lo que tampoco necesitan descargar la hoja externa de iconos.

### Debate propuesto para el equipo

No hace falta decidir una migración global sin medirla. Conviene acordar una biblioteca principal para los componentes nuevos y probar una pantalla representativa antes de migrar las existentes. Para decidir, comparad:

- tiempo de implementación y familiaridad del equipo;
- peso comprimido que llega al navegador y CSS que bloquea la presentación;
- coherencia visual con Vector y posibilidad de reutilizar estilos Codex;
- accesibilidad, mantenimiento y disponibilidad de los componentes que FundingWiki necesita.

Una opción razonable es mantener las pantallas existentes mientras se decide y evitar introducir una tercera implementación para el mismo tipo de componente. Si se elige Codex como estándar, la migración puede hacerse por pantallas y eliminar Vuetify o Element Plus cuando ya no tengan usos.

## Recorrido de las peticiones a MediaWiki

En el estado actual, Vue llama a `/w/api.php` y `/w/load.php` en el dominio público `funding.wiki`. Como describió el equipo, esas peticiones pasan por el servidor con IP pública y vuelven al contenedor MediaWiki del mismo host. En cambio, cuando Django necesita validar una sesión, crear una página o sincronizarla, utiliza `MEDIAWIKI_INTERNAL_API_URL` (por defecto `http://mediawiki/api.php`) dentro de la red Docker.

Para centralizar mejor la integración, se puede debatir que las operaciones de API autenticadas desde Vue pasen por Django y que Django las reenvíe a MediaWiki por la URL interna, reutilizando la política existente de cookies. Eso requiere implementar un proxy o endpoints específicos que preserven métodos, parámetros, cuerpo, tokens CSRF, errores y cabeceras `Set-Cookie` necesarias para las cuentas temporales. No está implementado como proxy general. El CSS de `/w/load.php` puede seguir siendo una petición directa del navegador, ya que es un recurso estático de ResourceLoader y se beneficia de la caché del navegador.

## Estado resumido

- MediaWiki es la autoridad para cuentas, sesiones y documentación wiki; Django enlaza esas identidades con sus perfiles locales.
- Las cookies de MediaWiki viajan automáticamente desde el navegador y Django reenvía solo esa familia de cookies al servicio interno para validar la identidad.
- `LayoutExport` entrega el marco de Vector a Vue; `FundingWikiIssues` sincroniza hacia Django los cambios hechos en páginas wiki de issues.
- FundingWiki usa Vue con Vuetify y Element Plus; Codex/Vector se conserva como estilo compartido diferido y su uso como biblioteca de componentes queda abierto a decisión del equipo.
- La portada tiene una caja HTML nativa inmediata, recursos estáticos comprimidos y sidebar cerrado por defecto.
- Las peticiones de Vue a la API de MediaWiki aún usan la ruta pública. El proxy general a través de Django es una propuesta para debatir, no una característica actual.
