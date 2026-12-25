# Nudo libre

Un nudo libre no parte de una configuración conocida: usted agrega **barras** y **operaciones**
(cortes, placas, pernos y soldaduras) hasta armarlo, y CalculiX lo resuelve completo.

**Todavía no hay verificaciones de la norma, reporte ni pandeo.** Los resultados son las fuerzas en
los pernos y las soldaduras y la deformación plástica de las piezas: no dicen si el nudo cumple. Si
la conexión está en el catálogo, use su tipo, porque ahí están todas las fórmulas de la norma.

## Cómo se arma un nudo

1. En *Geometría › Barras*, dé el perfil y la dirección de cada barra. Al menos una **sostiene el
   nudo**: sus extremos son los apoyos del modelo.
2. En *Geometría › Operaciones*, agregue lo que une las barras. Las operaciones se hacen en el orden
   de la lista, y cada una puede usar las piezas de las anteriores.
3. En *Cargas*, dé las fuerzas de cada barra.
4. En *Análisis*, use *Resolver*.

El dibujo se actualiza con cada cambio y muestra en rojo la barra o la operación elegida. Si una
operación no se puede hacer, aparece en rojo en la lista con el motivo, y el dibujo llega hasta la
anterior. *Ctrl+Z* deshace.

Cada barra W tiene tres piezas: el **alma**, el **ala +z** y el **ala −z**, según el lado del eje z de
la barra donde está cada ala.

## Barras

Los ejes del nudo son x e y horizontales y z hacia arriba. Los de una barra son x a lo largo,
alejándose del nudo, z en el plano de su alma y y perpendicular al alma. En una barra vertical hacia
arriba, su eje z coincide con el eje x del nudo.

| Dato | Qué es |
|---|---|
| Dirección en planta | Ángulo desde el eje x del nudo hacia el eje y |
| Pendiente | Ángulo sobre la horizontal: 90 es una columna hacia arriba y −90 una hacia abajo |
| Giro sobre su eje | Con 0 el alma queda en un plano vertical |
| Excentricidad en y y en z | Del nudo al eje de la barra, en los ejes de la barra |
| Sostiene el nudo | Sus extremos son los apoyos |
| Sigue al otro lado del nudo | La barra es continua, como una columna que pasa |
| Extremos | De una barra continua que sostiene el nudo: articulados o empotrados |
| Largo | Del nudo al extremo del modelo. Vacío: tres veces la mayor dimensión del perfil |

Las barras quedan elásticas a más de un peralte de las uniones.

## Operaciones

El botón *Agregar* pone la operación nueva después de la elegida. *Par de rigidizadores* agrega dos
placas de altura completa a la barra que sostiene el nudo, con sus filetes al alma y a las alas; luego
se pueden mover o cambiar como cualquier placa.

### Corte

Corta una barra con la cara de una pieza, con una holgura si se quiere, o con un plano. Siempre queda el
lado del extremo lejano. En el corte con un plano se dan un punto y la dirección de lo que queda, en ejes
del nudo.

### Placa

Una placa plana de espesor constante, rectangular o con el contorno dado por sus vértices. *Recortar
con* la corta con la cara de otras piezas: es la forma más simple de que llegue justo a la cara de una
columna. Si la placa se mide en los ejes de una barra, queda el lado del extremo lejano de esa barra;
si no, el lado donde está su centro.

### Posición y orientación

La placa y los grupos de pernos se colocan con su centro (o el origen de sus vértices), en los ejes del
nudo o de una barra. La **orientación** es el plano que los contiene:

- **x-z**: en una barra, paralelo al alma.
- **x-y**: en una barra, paralelo a las alas.
- **y-z**: en una barra, transversal, como un rigidizador.
- **Otra dirección**: dé los ejes u y v.

El primer eje que nombra el plano es u y el segundo es v. El **giro** va de u hacia v.

### Placa de extremo

Una placa contra la cara de una pieza, en el extremo de una barra que se corta a ella. Le faltan sus
pernos y sus soldaduras, que son otras dos operaciones.

### Pernos

Un grupo de pernos a través de dos o más piezas paralelas y en contacto. Marque las piezas en cualquier
orden. Los pernos se dan como una retícula centrada o por la posición de cada uno. El programa hace los
agujeros en todas las piezas.

A corte, cada plano sigue la curva carga-deformación del Manual de AISC, Parte 7. A tracción, el perno se
estira y cede al llegar a su resistencia, pero **el modelo no lo rompe**.

### Soldadura

Une los bordes de una pieza que tocan la cara de otra. Un filete se deforma según el Manual de AISC,
Parte 8, así que los picos de los extremos se reparten. La penetración completa es una unión rígida. Sin
dar los bordes, se sueldan todos los que tocan la otra pieza.

## Cargas

Elija la barra arriba de la tabla. Sus fuerzas van en sus propios ejes, tal como actúan sobre el extremo
de la barra: N positiva en tracción. *Sección de las cargas*, en los datos de la barra, dice a qué
distancia del nudo se dan: el cortante de una viga dado en los pernos no lleva momento ahí, pero sí en la
cara de la columna.

*Fuerzas que trae* deja en la tabla solo las que la barra transmite. En las otras direcciones su extremo
queda sujeto. Una viga suelta de lado, sin nada que la sujete, puede impedir que el cálculo converja.

La tabla *Lo que llega al nudo* suma las fuerzas de las barras en los ejes del nudo. La barra que lo
sostiene toma esa suma como reacción. Si quiere **comprobar el equilibrio** con su análisis, dé también las
fuerzas de esa barra (la suma de sus dos lados si es continua): el programa avisa si no cierran. El
modelo no las usa. Tampoco incluye la carga axial que pasa por una columna continua sin entrar por el nudo.

En *Todas las conexiones*, el nudo libre se resuelve en las combinaciones marcadas en Cargas y queda
como *Incompleta*: no hay verificaciones que digan si cumple.

## Lo que el programa no ve

El programa no detecta piezas que se atraviesan, ni piezas que se tocan sin soldadura ni pernos: en el
modelo, cada una va por su lado. Revise la vista 3D antes de resolver.

## Resultados

El acero cede a 0.9 F<sub>y</sub> en LRFD y a F<sub>y</sub>/1.67 en ASD, porque ninguna fórmula de la
norma cubre un nudo cualquiera y el margen tiene que ir en el modelo.

*Análisis › Tabla* da, por combinación, el corte y la tracción de cada perno, la mayor fuerza de cada
soldadura (media en un décimo de su largo) y la deformación plástica de cada pieza. El último valor depende
del tamaño de malla: compare nudos con la misma malla.
